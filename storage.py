"""Atomic per-packet updates shared by the dashboard and agent API."""
import json
import math
import os
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path


EMBEDDING_DIMENSION = 768


def _validated_embedding(value):
    """Return a finite, non-zero 768-d vector without mutating the caller."""
    if isinstance(value, (str, bytes)):
        raise ValueError(f"embedding must contain exactly {EMBEDDING_DIMENSION} numbers")
    try:
        values = [float(item) for item in value]
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"embedding must contain exactly {EMBEDDING_DIMENSION} finite numbers") from exc
    if len(values) != EMBEDDING_DIMENSION or not all(math.isfinite(item) for item in values):
        raise ValueError(f"embedding must contain exactly {EMBEDDING_DIMENSION} finite numbers")
    norm = math.hypot(*values)
    if not math.isfinite(norm) or norm == 0.0:
        raise ValueError("embedding must have a finite, non-zero norm")
    return values


def _cosine(left, right):
    numerator = math.fsum(a * b for a, b in zip(left, right))
    left_norm = math.hypot(*left)
    right_norm = math.hypot(*right)
    if not left_norm or not right_norm:
        raise ValueError("embedding must not be a zero vector")
    return numerator / (left_norm * right_norm)


def _ranked_memory(records, task_id, limit):
    """Prefer same-task records, then the closest records within each group."""
    records.sort(key=lambda item: (0 if task_id and item[1].get("task_id") == task_id else 1, -item[0]))
    results = []
    for similarity, record in records[:limit]:
        result = {key: value for key, value in record.items()
                  if key not in ("embedding", "vector_distance")}
        result["similarity"] = similarity
        results.append(result)
    return results


@lru_cache
def cloud_client(project):
    from google.cloud import firestore
    return firestore.Client(project=project)


class StaleRevision(Exception):
    pass


class Store:
    def __init__(self, path=None):
        project = None if path else os.getenv("GOOGLE_CLOUD_PROJECT")
        self.client = cloud_client(project) if project else None
        self.cloud = self.client.collection("handoff_packets") if self.client is not None else None
        self.memory = self.client.collection("handoff_memory") if self.client is not None else None
        self.path = path or os.getenv("HANDOFF_DB") or str(Path(__file__).with_name("reviews.sqlite"))
        if self.cloud is None:
            with closing(self.connect()) as db, db:
                db.execute("CREATE TABLE IF NOT EXISTS packets (id TEXT PRIMARY KEY, updated REAL, data TEXT)")
                db.execute("CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, data TEXT)")
                db.execute("CREATE TABLE IF NOT EXISTS memory (id TEXT PRIMARY KEY, task_id TEXT, updated REAL, data TEXT)")
                db.execute("CREATE INDEX IF NOT EXISTS packets_updated ON packets(updated DESC)")
                db.execute("CREATE INDEX IF NOT EXISTS memory_task_updated ON memory(task_id, updated DESC)")

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def atomic(self, operation):
        """All reads precede writes so one operation works in either backend."""
        if self.cloud is not None:
            from google.cloud import firestore
            collections = {"packets": self.cloud, "tasks": self.client.collection("handoff_tasks")}

            @firestore.transactional
            def apply(tx):
                def read(table, key):
                    return collections[table].document(key).get(transaction=tx).to_dict()

                def write(table, key, value):
                    tx.set(collections[table].document(key), value)

                return operation(read, write)
            return apply(self.client.transaction())

        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")

            def read(table, key):
                row = db.execute(f"SELECT data FROM {table} WHERE id=?", (key,)).fetchone()
                return json.loads(row[0]) if row else None

            def write(table, key, value):
                if table == "tasks":
                    db.execute("INSERT OR REPLACE INTO tasks VALUES (?,?)", (key, json.dumps(value)))
                else:
                    db.execute("INSERT OR REPLACE INTO packets VALUES (?,?,?)",
                               (key, value["updated"], json.dumps(value)))

            return operation(read, write)

    def change(self, key, transform):
        def apply(read, write):
            old = read("packets", key)
            new = transform(old)
            if new is not None:
                write("packets", key, new)
            return new or old
        return self.atomic(apply)

    def claim(self, task_id, key, parent, transform):
        def apply(read, write):
            old = read("packets", key)
            new = transform(old)
            if new is None:
                return old
            head = read("tasks", task_id)
            current = head["id"] if head else None
            if current != key and parent and parent != current:
                raise StaleRevision("A newer revision exists. Open the latest review to edit it.")
            revision = head["revision"] if head else 0
            if current != key:
                revision += 1
                if current:
                    prior = read("packets", current)
                    if isinstance(prior, dict):
                        prior.update(state="superseded", updated=new["updated"])
                        prior.setdefault("events", []).append(
                            {"at": new["updated"], "label": "Replaced by revision " + str(revision)})
                        write("packets", current, prior)
                write("tasks", task_id, {"id": key, "revision": revision})
            new.update(task_id=task_id, revision=revision)
            write("packets", key, new)
            return new
        return self.atomic(apply)

    def get(self, key):
        if self.cloud is not None:
            return self.cloud.document(key).get().to_dict()
        with closing(self.connect()) as db:
            row = db.execute("SELECT data FROM packets WHERE id=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def get_current(self, key):
        """Read a packet and verify its task head in one storage transaction."""
        def apply(read, _write):
            record = read("packets", key)
            if not record or not record.get("task_id"):
                return record
            head = read("tasks", record["task_id"])
            if not isinstance(head, dict) or head.get("id") != key:
                return dict(record, state="superseded")
            return record
        return self.atomic(apply)

    def recent(self):
        if self.cloud is not None:
            return [doc.to_dict() for doc in self.cloud.order_by("updated", direction="DESCENDING").limit(100).stream()]
        with closing(self.connect()) as db:
            return [json.loads(row[0]) for row in db.execute("SELECT data FROM packets ORDER BY updated DESC LIMIT 100")]

    def remember(self, record):
        """Idempotently store one approved packet's 768-d memory record."""
        if not isinstance(record, dict):
            raise ValueError("memory record must be a dictionary")
        key = record.get("id")
        if not isinstance(key, str) or not key:
            raise ValueError("memory record id must be a nonempty string")
        task_id = record.get("task_id")
        if not isinstance(task_id, str) or not task_id:
            raise ValueError("memory record task_id must be a nonempty string")
        try:
            updated = float(record.get("updated", record.get("approved_at")))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("memory record updated must be a finite number") from exc
        if not math.isfinite(updated):
            raise ValueError("memory record updated must be a finite number")
        saved = dict(record, id=key, task_id=task_id, updated=updated,
                     embedding=_validated_embedding(record.get("embedding")))

        if self.memory is not None:
            from google.cloud.firestore_v1.vector import Vector
            cloud_record = dict(saved, embedding=Vector(saved["embedding"]))
            self.memory.document(key).set(cloud_record)
        else:
            with closing(self.connect()) as db, db:
                db.execute("INSERT OR REPLACE INTO memory VALUES (?,?,?,?)",
                           (key, task_id, updated, json.dumps(saved)))
        return saved

    def get_memory(self, key):
        if self.memory is not None:
            return self.memory.document(key).get().to_dict()
        with closing(self.connect()) as db:
            row = db.execute("SELECT data FROM memory WHERE id=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def search_memory(self, query_embedding, *, task_id=None, limit=5, timeout=None):
        """Return nearest records without their raw vectors, preferring the same task."""
        vector = _validated_embedding(query_embedding)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 1000:
            raise ValueError("memory search limit must be an integer from 1 to 1000")

        if self.memory is not None:
            from google.cloud.firestore_v1.base_vector_query import DistanceMeasure
            from google.cloud.firestore_v1.vector import Vector
            candidate_limit = min(1000, max(limit, 20 if task_id else limit * 4))
            query = self.memory.find_nearest(
                vector_field="embedding",
                query_vector=Vector(vector),
                distance_measure=DistanceMeasure.COSINE,
                limit=candidate_limit,
                distance_result_field="vector_distance",
            )
            candidates = []
            for document in query.stream(timeout=timeout):
                record = document.to_dict()
                if not isinstance(record, dict):
                    continue
                try:
                    distance = float(record.get("vector_distance"))
                except (TypeError, ValueError, OverflowError):
                    continue
                if math.isfinite(distance):
                    candidates.append((1.0 - distance, record))
            return _ranked_memory(candidates, task_id, limit)

        candidates = []
        with closing(self.connect()) as db:
            rows = db.execute("SELECT data FROM memory").fetchall()
        for row in rows:
            try:
                record = json.loads(row[0])
                if not isinstance(record, dict):
                    continue
                stored = _validated_embedding(record.get("embedding"))
                similarity = _cosine(vector, stored)
            except (json.JSONDecodeError, TypeError, ValueError, OverflowError):
                continue
            if math.isfinite(similarity):
                candidates.append((similarity, record))
        return _ranked_memory(candidates, task_id, limit)
