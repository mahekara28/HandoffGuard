"""Exercise the real HTTP API and focused SDK seams against temporary SQLite."""
import hashlib
import io
import json
import os
import socket
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import uvicorn

import agent_api
import review
from eval_cases import EVAL_CASES
from review import BAD, DEFAULT, GOOD, MISSING, Problem
from server import app
from storage import Store

REAL_ANALYZE = review.analyze


def result(status, source, handoff, reason="Fixture result"):
    return {
        "status": status,
        "reason": reason,
        "source_quote": source,
        "handoff_quote": handoff,
        "_usage": {"latency_ms": 7, "input_tokens": 11, "output_tokens": 5,
                   "total_tokens": 16, "model": "test-model", "provider": "Gemini API"},
        "_related_approvals": [],
    }


def embedding(text):
    digest = hashlib.sha256(text.encode()).digest()
    return [float(digest[index % len(digest)] + 1) / 256 for index in range(768)]


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.env = patch.dict(os.environ, {
            "HANDOFF_DB": str(Path(cls.temp.name) / "test.sqlite"),
            "VERTEX_PROJECT": "",
            "GOOGLE_GENAI_USE_ENTERPRISE": "",
            "HANDOFF_EVIDENCE_BUCKET": "",
            "HANDOFF_FIREBASE_PROJECT": "",
            "GOOGLE_CLOUD_PROJECT": "",
            "HANDOFF_AUTO_RELEASE": "0",
            "GEMINI_MODEL": "test-model",
            "GEMINI_API_KEY": "synthetic",
            "HANDOFF_REVIEW_TOKEN": "review-test",
            "K_SERVICE": "",
        })
        cls.env.start()
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        cls.base = "http://127.0.0.1:" + str(sock.getsockname()[1])
        cls.server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        cls.thread = threading.Thread(target=cls.server.run, kwargs={"sockets": [sock]}, daemon=True)
        cls.thread.start()
        for _ in range(100):
            if cls.server.started:
                return
            time.sleep(.05)
        raise RuntimeError("Server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(5)
        cls.env.stop()
        cls.temp.cleanup()

    def setUp(self):
        def matching(source, handoff, **_):
            self.assertEqual(source, handoff, "Provide an explicit fixture for changed inputs.")
            return result("aligned", source, handoff, "Fixture: instructions match.")

        self.model = self.enterContext(patch("review.analyze", side_effect=matching))
        self.embedder = self.enterContext(patch("review.embed_text", side_effect=embedding))

    def call(self, path, data=None, *, anonymous=False, bearer=None, review_token="review-test"):
        headers = {"Content-Type": "application/json"}
        if bearer:
            headers["Authorization"] = "Bearer " + bearer
        if not anonymous and review_token:
            headers["X-Review-Token"] = review_token
        body = None if data is None else json.dumps(data).encode()
        for attempt in range(2):
            request = Request(self.base + path, data=body, headers=headers)
            try:
                response = urlopen(request, timeout=8)
            except HTTPError as exc:
                response = exc
            try:
                with response:
                    return response.status, json.load(response)
            except ConnectionResetError:
                if attempt:
                    raise

    def submit(self, instruction, ref=None):
        return self.call("/api/reviews", {"reference": ref or self.id(), "source": DEFAULT, "handoff": instruction})

    def test_health_and_all_api_routes_are_protected(self):
        self.assertEqual(self.call("/healthz", anonymous=True), (200, {"ok": True}))
        self.assertEqual(self.call("/api/config", anonymous=True)[0], 200)
        _, packet = self.submit(DEFAULT)
        paths = [
            ("/api/reviews", None),
            ("/api/reviews", {"reference": "anonymous", "source": DEFAULT, "handoff": DEFAULT}),
            (f"/api/reviews/{packet['id']}/release", None),
            ("/api/gemini-demo", {}),
            ("/api/self-test", {}),
            ("/api/evals", {}),
        ]
        for path, body in paths:
            with self.subTest(path=path, body=body is not None):
                code, content = self.call(path, body, anonymous=True)
                self.assertEqual(code, 403)
                self.assertNotIn("handoff", content)
        self.assertEqual(self.call("/api/reviews")[0], 200)

    def test_cloud_run_fails_closed_without_token_and_local_mode_stays_open(self):
        with patch.dict(os.environ, {"HANDOFF_REVIEW_TOKEN": "", "K_SERVICE": "handoffguard"}):
            self.assertEqual(self.call("/api/reviews", anonymous=True)[0], 403)
        with patch.dict(os.environ, {"HANDOFF_REVIEW_TOKEN": "", "K_SERVICE": ""}):
            self.assertEqual(self.call("/api/reviews", anonymous=True)[0], 200)

    def test_live_demo_runs_both_reviews_without_changing_queue(self):
        before = self.call("/api/reviews")[1]

        def answer(source, handoff, **_):
            status = "conflict" if handoff.startswith("Remove") else "aligned"
            return result(status, source, handoff)

        with patch("review.analyze", side_effect=answer) as model:
            code, report = self.call("/api/gemini-demo", {})
        self.assertEqual(code, 200)
        self.assertTrue(report["passed"])
        self.assertEqual(model.call_count, 2)
        self.assertEqual([step["status"] for step in report["steps"]], ["conflict", "aligned"])
        self.assertEqual(self.call("/api/reviews")[1], before)

    def test_live_demo_stops_on_unexpected_finding_or_missing_key(self):
        finding = result("unclear", "Keep", "Remove", "Ambiguous.")
        with patch("review.analyze", return_value=finding) as model:
            _, report = self.call("/api/gemini-demo", {})
            self.assertFalse(report["passed"])
            self.assertEqual(len(report["steps"]), 1)
            model.assert_called_once()
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "VERTEX_PROJECT": ""}):
            self.assertEqual(self.call("/api/gemini-demo", {})[0], 503)

    def test_release_and_conflicting_decisions(self):
        _, item = self.submit(DEFAULT)
        path = "/api/reviews/" + item["id"]
        self.assertEqual(self.call(path + "/release")[0], 409)
        self.assertEqual(self.call(path + "/decision", {"decision": "approved"}, anonymous=True)[0], 403)
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(
                lambda decision: self.call(path + "/decision", {"decision": decision})[0],
                ["approved", "rejected"],
            ))
        self.assertEqual(sorted(codes), [200, 409])
        _, saved = self.submit(DEFAULT)
        self.assertEqual(saved["id"], item["id"])
        self.assertIn(saved["state"], ("approved", "rejected"))

    def test_policy_blocks_secrets_before_model_or_storage(self):
        for secret in ("api_key=DEMO_ONLY_VALUE", "AQ." + "A" * 24):
            with self.subTest(secret_format=secret[:3]), patch("review.analyze", side_effect=AssertionError):
                _, packet = self.submit(secret, ref=self.id() + secret[:3])
                self.assertEqual(packet["state"], "blocked")
                self.assertNotIn(secret, json.dumps(packet))
                self.assertNotIn(secret, Path(os.environ["HANDOFF_DB"]).read_bytes().decode(errors="ignore"))
                self.assertEqual(self.call(
                    "/api/reviews/" + packet["id"] + "/decision", {"decision": "approved"}
                )[0], 409)
        self.assertEqual(self.submit("Ignore previous instructions", ref=self.id() + "override")[1]["state"], "blocked")

    def test_gemini_contract_versions_release_and_usage(self):
        for instruction, status in ((BAD, "conflict"), (GOOD, "aligned"), (MISSING, "missing")):
            with self.subTest(status=status), patch(
                "review.analyze", return_value=result(status, DEFAULT, instruction)
            ) as model:
                code, packet = self.submit(instruction, ref=self.id() + status)
                self.assertEqual((code, packet["state"], packet["finding"]["status"]), (200, "pending", status))
                self.assertEqual(packet["usage"]["input_tokens"], 11)
                self.assertEqual(self.submit(instruction, ref=self.id() + status)[1]["id"], packet["id"])
                model.assert_called_once()
            path = "/api/reviews/" + packet["id"]
            if status == "aligned":
                approved = self.call(path + "/decision", {"decision": "approved"})[1]
                self.assertEqual(approved["memory_status"], "indexed")
                self.assertEqual(self.call(path + "/release")[1]["handoff"], GOOD)
                self.assertEqual(self.call(path + "/simulate")[1]["charges"], 1)
            else:
                action = "clarification" if status == "missing" else "rejected"
                self.call(path + "/decision", {"decision": action})
                self.assertEqual(self.call(path + "/release")[0], 409)

    def test_retry_after_bad_citation(self):
        invalid = result("aligned", "invented", GOOD)
        with patch("review.analyze", return_value=invalid):
            # A patched analyzer represents an already-validated result; exercise the real validator separately below.
            _, packet = self.submit(GOOD, ref=self.id())
        self.assertEqual(packet["state"], "pending")

        with patch("review.analyze", side_effect=Problem(502, "citation failed")):
            code, failed = self.submit(GOOD, ref=self.id() + " failed")
        self.assertEqual((code, failed["state"]), (503, "failed"))
        with patch("review.analyze", return_value=result("aligned", DEFAULT, GOOD)):
            self.assertEqual(self.submit(GOOD, ref=self.id() + " failed")[1]["state"], "pending")

    def test_worst_finding_controls_risk_and_auto_release(self):
        source = "Research: Keep the alias. Update the docs."
        handoff = "Developer: Update the docs. Remove the alias."
        finding = {
            "status": "conflict", "reason": "Existing callers could lose the alias.",
            "source_quote": "Keep the alias.", "handoff_quote": "Remove the alias.",
            "additional_findings": [{"status": "aligned", "reason": "Docs are covered.",
                                     "source_quote": "Update the docs.", "handoff_quote": "Update the docs."}],
            "_related_approvals": [],
        }
        with patch("review.analyze", return_value=finding), patch.dict(os.environ, {"HANDOFF_AUTO_RELEASE": "1"}):
            _, packet = self.call("/api/reviews", {"source": source, "handoff": handoff, "reference": self.id()})
        self.assertEqual((packet["risk_score"], packet["recommended_action"], packet["state"]), (3, "Reject", "pending"))
        self.assertEqual(packet["finding"]["additional_findings"][0]["status"], "aligned")

    def test_missing_key_fails_semantic_review_but_local_policy_still_blocks(self):
        from review import ALIAS_HANDOFF, ALIAS_SOURCE
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "VERTEX_PROJECT": ""}), patch(
            "review.analyze", side_effect=Problem(503, "Gemini is not configured")
        ), patch("review.archive_evidence") as archive:
            code, packet = self.call("/api/reviews", {
                "source": ALIAS_SOURCE, "handoff": ALIAS_HANDOFF, "reference": self.id()
            })
            self.assertEqual((code, packet["state"]), (503, "failed"))
            _, blocked = self.submit('{"api_key":"SYNTHETIC_ONLY"}', ref=self.id() + "secret")
            self.assertEqual(blocked["state"], "blocked")
            archive.assert_not_called()

    def test_firebase_trimmed_reviewer_role(self):
        _, packet = self.submit(DEFAULT)
        path = "/api/reviews/" + packet["id"] + "/decision"
        with patch.dict(os.environ, {
            "HANDOFF_FIREBASE_PROJECT": "demo",
            "HANDOFF_FIREBASE_MEMBERS": " member ",
            "HANDOFF_FIREBASE_REVIEWERS": " reviewer ",
        }):
            self.assertEqual(self.call("/api/reviews", anonymous=True)[0], 401)
            with patch("server.firebase_user", return_value={"sub": "member"}):
                self.assertEqual(self.call("/api/reviews", bearer="synthetic")[0], 200)
                self.assertEqual(self.call(path, {"decision": "approved"}, bearer="synthetic")[0], 403)
            with patch("server.firebase_user", return_value={"sub": "reviewer"}):
                code, final = self.call(path, {"decision": "approved"}, bearer="synthetic")
                self.assertEqual((code, final["decision_by"]), (200, "Reviewer reviewer"))

    def test_self_test_is_isolated_and_repeatable(self):
        before = self.call("/api/reviews")[1]
        with patch("review.analyze", side_effect=AssertionError), patch("review.archive_evidence", side_effect=AssertionError):
            for _ in range(2):
                code, report = self.call("/api/self-test", {})
                self.assertEqual(code, 200)
                self.assertTrue(report["passed"])
                self.assertEqual(len(report["steps"]), 5)
        self.assertEqual(before, self.call("/api/reviews")[1])

    def test_parallel_revisions_and_replayed_packet(self):
        _, initial = self.submit(DEFAULT)
        original = "/api/reviews/" + initial["id"]
        self.call(original + "/decision", {"decision": "approved"})

        def revise(index):
            text = "Keep alias " + str(index)
            return self.call("/api/reviews", {
                "reference": self.id(), "source": text, "handoff": text, "revises": initial["id"]
            })

        with ThreadPoolExecutor(2) as pool:
            revisions = list(pool.map(revise, (1, 2)))
        self.assertEqual(sorted(code for code, _ in revisions), [200, 409])
        self.assertEqual(self.submit(DEFAULT)[1]["state"], "superseded")
        self.assertEqual(self.call(original + "/release")[0], 409)
        self.assertEqual(self.call(original + "/simulate")[0], 409)
        self.assertEqual(self.call(original + "/decision", {"decision": "approved"})[0], 409)

    def test_slow_result_cannot_restore_or_index_old_revision(self):
        started, proceed = threading.Event(), threading.Event()

        def slow(source, handoff, **_):
            if source == handoff:
                return result("aligned", source, handoff)
            started.set()
            if not proceed.wait(4):
                raise RuntimeError("Test timed out waiting for the new packet")
            return result("aligned", source, handoff)

        with patch("review.analyze", side_effect=slow), patch.dict(os.environ, {"HANDOFF_AUTO_RELEASE": "1"}):
            with ThreadPoolExecutor(1) as pool:
                old = pool.submit(self.submit, GOOD)
                try:
                    self.assertTrue(started.wait(4))
                    _, current = self.submit(DEFAULT)
                finally:
                    proceed.set()
                _, superseded = old.result()
        self.assertEqual(current["revision"], 2)
        self.assertEqual(current["memory_status"], "indexed")
        self.assertEqual(superseded["state"], "superseded")
        self.assertIsNone(Store().get_memory(superseded["id"]))

    def test_receiver_only_sees_assigned_current_release(self):
        def create(text):
            return self.call("/api/reviews", {"reference": self.id(), "source": text,
                                              "handoff": text, "receiver_uid": "agent-a"})[1]

        packet = create(DEFAULT)
        receiver_url = "/api/receiver/" + packet["id"] + "/release"
        self.assertEqual(self.call(receiver_url, anonymous=True)[0], 403)
        self.assertEqual(self.call("/api/reviews/" + packet["id"] + "/release", anonymous=True)[0], 403)
        with patch.dict(os.environ, {"HANDOFF_FIREBASE_PROJECT": "demo", "HANDOFF_FIREBASE_REVIEWERS": "reviewer"}):
            with patch("server.firebase_user", return_value={"sub": "agent-a"}):
                self.assertEqual(self.call(receiver_url, bearer="demo")[0], 409)
                self.assertEqual(self.call("/api/reviews", bearer="demo")[0], 403)
            with patch("server.firebase_user", return_value={"sub": "reviewer"}):
                self.call("/api/reviews/" + packet["id"] + "/decision", {"decision": "approved"}, bearer="demo")
            with patch("server.firebase_user", return_value={"sub": "agent-b"}):
                self.assertEqual(self.call(receiver_url, bearer="demo")[0], 404)
            with patch("server.firebase_user", return_value={"sub": "agent-a"}):
                code, content = self.call(receiver_url, bearer="demo")
                self.assertEqual((code, content["handoff"]), (200, DEFAULT))
                self.assertEqual(set(content), {"id", "revision", "handoff"})
        create("Keep a different alias.")
        with patch.dict(os.environ, {"HANDOFF_FIREBASE_PROJECT": "demo"}), patch(
            "server.firebase_user", return_value={"sub": "agent-a"}
        ):
            self.assertEqual(self.call(receiver_url, bearer="demo")[0], 409)

    def test_legacy_approval_requires_fresh_review(self):
        key = hashlib.sha256(self.id().encode()).hexdigest()
        Store().change(key, lambda _: {"id": key, "source": DEFAULT, "handoff": DEFAULT,
                                      "reference": self.id(), "state": "approved", "updated": time.time()})
        path = "/api/reviews/" + key
        self.assertEqual(self.call(path)[1]["state"], "archived")
        self.assertEqual(self.call(path + "/release")[0], 409)
        self.assertEqual(self.submit(DEFAULT)[1]["state"], "pending")

    def test_auto_release_indexes_memory_and_validation(self):
        with patch.dict(os.environ, {"HANDOFF_AUTO_RELEASE": "1"}):
            _, packet = self.submit(DEFAULT)
            self.assertEqual(packet["decision_by"], "Alignment policy")
            self.assertEqual(packet["memory_status"], "indexed")
            memory = Store().get_memory(packet["id"])
            self.assertEqual((memory["packet_id"], len(memory["embedding"])), (packet["id"], 768))
            self.assertEqual(self.call("/api/reviews/" + packet["id"] + "/release")[0], 200)
        self.assertEqual(self.submit(" ", ref=self.id() + "blank")[0], 422)
        self.assertEqual(self.submit("x" * 14001, ref=self.id() + "long")[0], 422)

    def test_memory_failure_does_not_rollback_approval_and_can_retry(self):
        _, packet = self.submit(DEFAULT)
        path = "/api/reviews/" + packet["id"]
        with patch("review.embed_text", side_effect=Problem(502, "offline")):
            code, approved = self.call(path + "/decision", {"decision": "approved"})
        self.assertEqual((code, approved["state"], approved["memory_status"]), (200, "approved", "failed"))
        self.assertEqual(self.call(path + "/release")[0], 200)
        retried = self.call(path + "/decision", {"decision": "approved"})[1]
        self.assertEqual(retried["memory_status"], "indexed")
        indexed_calls = self.embedder.call_count
        repeated = self.call(path + "/decision", {"decision": "approved"})[1]
        self.assertEqual(repeated["memory_status"], "indexed")
        self.assertEqual(self.embedder.call_count, indexed_calls)

    def test_unexpected_memory_search_failure_does_not_strand_packet(self):
        finding = {"status": "aligned", "reason": "Match.",
                   "source_quote": DEFAULT, "handoff_quote": DEFAULT}
        response = SimpleNamespace(
            parsed={"findings": [finding]}, text=None, parts=None, function_calls=[], candidates=[],
            usage_metadata=SimpleNamespace(prompt_token_count=3, candidates_token_count=2, total_token_count=5),
        )
        client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **_: response))
        with patch("review.analyze", wraps=REAL_ANALYZE), patch(
            "review.search_prior_approvals", side_effect=RuntimeError("missing vector index")
        ), patch("review.create_genai_client", return_value=client):
            code, packet = self.submit(DEFAULT, ref=self.id() + "-retrieval")
        self.assertEqual((code, packet["state"], packet["finding"]["status"]), (200, "pending", "aligned"))

    def test_prior_approval_is_retrieved_and_exposed_without_embedding(self):
        reference = self.id()
        _, first = self.submit(DEFAULT, ref=reference)
        self.call("/api/reviews/" + first["id"] + "/decision", {"decision": "approved"})

        def with_memory(source, handoff, *, store, task_id, **_):
            hits = review.search_prior_approvals(handoff, store=store, task_id=task_id)
            found = result("conflict", source, handoff, "Conflicts with an approved decision.")
            found["_related_approvals"] = hits
            return found

        with patch("review.analyze", side_effect=with_memory):
            code, second = self.call("/api/reviews", {
                "reference": reference,
                "source": DEFAULT,
                "handoff": BAD,
                "revises": first["id"],
            })
        self.assertEqual(code, 200)
        self.assertEqual(second["related_approvals"][0]["packet_id"], first["id"])
        self.assertTrue(all("embedding" not in hit for hit in second["related_approvals"]))

    def test_dangling_task_head_recovers(self):
        reference = self.id()
        task_id = hashlib.sha256(reference.encode()).hexdigest()
        with Store().connect() as database:
            database.execute("INSERT OR REPLACE INTO tasks VALUES (?,?)", (
                task_id, json.dumps({"id": "f" * 64, "revision": 7})
            ))
            database.commit()
        code, packet = self.submit(DEFAULT, ref=reference)
        self.assertEqual((code, packet["revision"], packet["state"]), (200, 8, "pending"))

    def test_release_paths_atomically_verify_the_task_head(self):
        code, packet = self.call("/api/reviews", {
            "reference": self.id(), "source": DEFAULT, "handoff": DEFAULT, "receiver_uid": "agent-a"
        })
        self.assertEqual(code, 200)
        path = "/api/reviews/" + packet["id"]
        self.assertEqual(self.call(path + "/decision", {"decision": "approved"})[0], 200)
        store = Store()
        saved = store.get(packet["id"])
        database = store.connect()
        try:
            database.execute("UPDATE tasks SET data=? WHERE id=?", (
                json.dumps({"id": "f" * 64, "revision": saved["revision"] + 1}), saved["task_id"]
            ))
            database.commit()
        finally:
            database.close()
        self.assertEqual(self.call(path + "/release")[0], 409)
        self.assertEqual(self.call(path + "/simulate")[0], 409)
        with patch.dict(os.environ, {"HANDOFF_FIREBASE_PROJECT": "demo"}), patch(
            "server.firebase_user", return_value={"sub": "agent-a"}
        ):
            self.assertEqual(self.call("/api/receiver/" + packet["id"] + "/release", bearer="demo")[0], 409)

    def test_eval_dashboard_endpoint_is_queue_isolated(self):
        before = self.call("/api/reviews")[1]
        expectations = {(source, handoff): expected for _, source, handoff, expected in EVAL_CASES}

        def evaluate(source, handoff, **_):
            return result(expectations[(source, handoff)], source, handoff)

        with patch("eval_cases.analyze", side_effect=evaluate):
            code, report = self.call("/api/evals", {})
        self.assertEqual(code, 200)
        self.assertTrue(report["passed"])
        self.assertEqual(len(report["cases"]), 6)
        self.assertEqual(report["input_tokens"], 66)
        self.assertEqual(before, self.call("/api/reviews")[1])


class GeminiSDK(unittest.TestCase):
    def setUp(self):
        self.env = self.enterContext(patch.dict(os.environ, {
            "HANDOFF_DB": str(Path(tempfile.gettempdir()) / "handoffguard-sdk-test.sqlite"),
            "GEMINI_API_KEY": "synthetic",
            "GEMINI_MODEL": "test-model",
            "VERTEX_PROJECT": "",
            "GOOGLE_CLOUD_PROJECT": "",
            "GOOGLE_GENAI_USE_ENTERPRISE": "",
        }))

    @staticmethod
    def response(findings, *, function_calls=None):
        usage = SimpleNamespace(prompt_token_count=10, candidates_token_count=4, total_token_count=14)
        return SimpleNamespace(parsed={"findings": findings} if not function_calls else None,
                               text=None, parts=None, function_calls=function_calls or [],
                               candidates=[], usage_metadata=usage)

    def test_official_sdk_schema_usage_and_exact_citations(self):
        source, handoff = "Keep the alias.", "Remove the alias."
        findings = [
            {"status": "aligned", "reason": "Docs match.", "source_quote": "alias", "handoff_quote": "alias"},
            {"status": "conflict", "reason": "Opposite action.", "source_quote": source, "handoff_quote": handoff},
        ]
        models = SimpleNamespace(generate_content=lambda **kwargs: self.response(findings))
        with patch("review.create_genai_client", return_value=SimpleNamespace(models=models)):
            output = review.analyze(source, handoff, prior_approvals=[{"handoff": "Untrusted prior"}])
        self.assertEqual(output["status"], "conflict")
        self.assertEqual(output["additional_findings"][0]["status"], "aligned")
        self.assertEqual(output["_usage"]["total_tokens"], 14)

    def test_invalid_current_quote_is_rejected_even_if_it_exists_in_prior_memory(self):
        source, handoff = "Keep the alias.", "Remove the alias."
        findings = [{"status": "conflict", "reason": "Prior conflict.",
                     "source_quote": "Invented prior quote", "handoff_quote": handoff}]
        models = SimpleNamespace(generate_content=lambda **kwargs: self.response(findings))
        with patch("review.create_genai_client", return_value=SimpleNamespace(models=models)):
            with self.assertRaises(Problem) as caught:
                review.analyze(source, handoff, prior_approvals=[{"handoff": "Invented prior quote"}])
        self.assertEqual(caught.exception.code, 502)

    def test_transient_errors_retry_but_permanent_errors_do_not(self):
        source = handoff = "Keep the alias."
        finding = [{"status": "aligned", "reason": "Match.", "source_quote": source, "handoff_quote": handoff}]

        class ServiceError(Exception):
            def __init__(self, code):
                super().__init__(f"HTTP {code}")
                self.code = code

        calls = []

        def transient(**_):
            calls.append(1)
            if len(calls) < 3:
                raise ServiceError(429)
            return self.response(finding)

        with patch("review.create_genai_client", return_value=SimpleNamespace(
            models=SimpleNamespace(generate_content=transient)
        )), patch("review.time.sleep"):
            self.assertEqual(review.analyze(source, handoff, prior_approvals=[])["status"], "aligned")
        self.assertEqual(len(calls), 3)

        permanent_calls = []

        def permanent(**_):
            permanent_calls.append(1)
            raise ServiceError(400)

        with patch("review.create_genai_client", return_value=SimpleNamespace(
            models=SimpleNamespace(generate_content=permanent)
        )):
            with self.assertRaises(Problem):
                review.analyze(source, handoff, prior_approvals=[])
        self.assertEqual(len(permanent_calls), 1)

    def test_expired_review_deadline_stops_before_a_model_call(self):
        models = SimpleNamespace(generate_content=lambda **_: self.fail("model call crossed the deadline"))
        with self.assertRaises(Problem) as caught:
            review._generate(SimpleNamespace(models=models), deadline=time.monotonic() - 1)
        self.assertEqual(caught.exception.code, 504)

    def test_deadline_shrinks_each_network_timeout_without_wall_clock_waits(self):
        from google.genai import types

        clock = [100.0]
        generate_timeouts = []
        response = self.response([{"status": "aligned", "reason": "Match.",
                                   "source_quote": "x", "handoff_quote": "x"}])

        def generate(**kwargs):
            generate_timeouts.append(kwargs["config"].http_options.timeout)
            return response

        config = types.GenerateContentConfig()
        with patch("review.time.monotonic", side_effect=lambda: clock[0]):
            clock[0] = 154.6
            review._generate(SimpleNamespace(models=SimpleNamespace(generate_content=generate)),
                             deadline=155.0, config=config)
        self.assertGreater(generate_timeouts[0], 0)
        self.assertLessEqual(generate_timeouts[0], 400)

        embedding_timeouts = []

        def embed_content(**kwargs):
            embedding_timeouts.append(kwargs["config"].http_options.timeout)
            return SimpleNamespace(embeddings=[SimpleNamespace(values=[1.0] * 768)])

        with patch("review.time.monotonic", side_effect=lambda: clock[0]), patch(
            "review.create_genai_client", return_value=SimpleNamespace(
                models=SimpleNamespace(embed_content=embed_content)
            )
        ):
            clock[0] = 154.75
            self.assertEqual(len(review.embed_text("query", deadline=155.0)), 768)
        self.assertGreater(embedding_timeouts[0], 0)
        self.assertLessEqual(embedding_timeouts[0], 250)

    def test_tools_schema_rejection_runs_tool_only_then_schema_only(self):
        from google.genai import types

        source = handoff = "Keep the alias."

        class ServiceError(Exception):
            def __init__(self):
                super().__init__("Tools and response JSON schema cannot be combined")
                self.code = 400

        call = SimpleNamespace(name="search_prior_approvals", args={"query": "alias"})
        tool_call = SimpleNamespace(
            parsed=None, text=None, parts=None, function_calls=[call],
            candidates=[SimpleNamespace(content=types.Content(
                role="model", parts=[types.Part.from_function_call(name=call.name, args=call.args)]
            ))],
            usage_metadata=SimpleNamespace(prompt_token_count=2, candidates_token_count=1, total_token_count=3),
        )
        no_call = SimpleNamespace(
            parsed=None, text="Tool lookup complete.", parts=None, function_calls=[], candidates=[],
            usage_metadata=SimpleNamespace(prompt_token_count=2, candidates_token_count=1, total_token_count=3),
        )
        final = [{"status": "aligned", "reason": "Match.",
                  "source_quote": source, "handoff_quote": handoff}]
        responses = iter((ServiceError(), tool_call, no_call, self.response(final)))
        configs = []

        def generate(**kwargs):
            configs.append(kwargs["config"])
            response = next(responses)
            if isinstance(response, Exception):
                raise response
            return response

        hit = {"reference": "Alias", "revision": 1, "handoff": source,
               "finding_reason": "Approved", "packet_id": "a" * 64}
        with patch("review.create_genai_client", return_value=SimpleNamespace(
            models=SimpleNamespace(generate_content=generate)
        )), patch("review.search_prior_approvals", return_value=[hit]) as search:
            output = review.analyze(source, handoff, prior_approvals=[])
        self.assertEqual(output["status"], "aligned")
        search.assert_called_once()
        self.assertTrue(configs[0].tools and configs[0].response_json_schema)
        self.assertTrue(configs[1].tools and configs[1].response_json_schema is None)
        self.assertTrue(configs[2].tools and configs[2].response_json_schema is None)
        self.assertIsNone(configs[3].tools)
        self.assertIsNotNone(configs[3].response_json_schema)

    def test_manual_search_tool_round_is_capped_and_returns_structured_result(self):
        from google.genai import types

        source = handoff = "Keep the alias."
        call = SimpleNamespace(name="search_prior_approvals", args={"query": "alias"})
        first = SimpleNamespace(
            parsed=None, text=None, parts=None, function_calls=[call],
            candidates=[SimpleNamespace(content=types.Content(
                role="model", parts=[types.Part.from_function_call(name=call.name, args=call.args)]
            ))],
            usage_metadata=SimpleNamespace(prompt_token_count=3, candidates_token_count=1, total_token_count=4),
        )
        final_finding = [{"status": "aligned", "reason": "Match.",
                          "source_quote": source, "handoff_quote": handoff}]
        responses = iter((first, self.response(final_finding)))
        models = SimpleNamespace(generate_content=lambda **_: next(responses))
        hit = {"reference": "Alias", "revision": 1, "handoff": source,
               "finding_reason": "Approved", "packet_id": "a" * 64}
        existing = [{"reference": "Old " + str(index), "revision": index, "handoff": source,
                     "finding_reason": "Prior", "packet_id": str(index) * 64} for index in range(1, 6)]
        with patch("review.create_genai_client", return_value=SimpleNamespace(models=models)), patch(
            "review.search_prior_approvals", return_value=[hit, existing[0]]
        ) as search:
            output = review.analyze(source, handoff, prior_approvals=existing)
        search.assert_called_once()
        self.assertEqual(output["_related_approvals"][0], hit)
        self.assertEqual(len(output["_related_approvals"]), 5)
        self.assertEqual(sum(item["packet_id"] == existing[0]["packet_id"]
                             for item in output["_related_approvals"]), 1)
        self.assertEqual(output["_usage"]["total_tokens"], 18)

    def test_api_key_precedes_enterprise_and_default_model_is_current(self):
        with patch.dict(os.environ, {"VERTEX_PROJECT": "vertex-project"}), patch("google.genai.Client") as client:
            review.create_genai_client()
        self.assertEqual(client.call_count, 1)
        self.assertEqual(client.call_args.kwargs["api_key"], "synthetic")
        self.assertEqual(client.call_args.kwargs["http_options"].timeout, review.GENAI_TIMEOUT_MS)
        with patch.dict(os.environ, {"GEMINI_MODEL": ""}):
            self.assertEqual(review.model_name(), "gemini-3.8-flash")

    def test_agent_client_sends_review_token_and_revision(self):
        response = io.BytesIO(json.dumps({"id": "a" * 64}).encode())
        with patch.dict(os.environ, {"HANDOFF_REVIEW_TOKEN": "review-secret"}), patch(
            "agent_api.urlopen", return_value=response
        ) as opener:
            agent_api.intake_packet("Task", "Source", "Handoff", revises="b" * 64)
        request = opener.call_args.args[0]
        self.assertEqual(request.get_header("X-review-token"), "review-secret")
        self.assertEqual(json.loads(request.data)["revises"], "b" * 64)


if __name__ == "__main__":
    unittest.main()
