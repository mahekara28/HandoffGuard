# HandoffGuard architecture

![GCP and Firebase deployment architecture](assets/gcp-architecture.png)

[Full-size PNG](assets/gcp-architecture.png) · [Editable MockFlow board](https://app.mockflow.com/ideaboard-demo/f44c06431b0f416d8c02a30f81c7e179) · [MockFlow export](assets/gcp-mockflow-export.png) · [Editable topology JSON](assets/gcp-architecture.mockflow.json)

## Deployment status

The public GitHub Pages site serves the walkthrough, architecture, and narrated MP4. The Python/SQLite review desk and offline release lifecycle were tested locally. GCP and Firebase are supported deployment configurations; a completed live cloud rollout or live model evaluation is not claimed here.

## Service and implementation map

| Boundary | Responsibility | Repository evidence |
| --- | --- | --- |
| Firebase Hosting | Optional HTTPS desk and Cloud Run rewrite | `firebase.json`, `firebase-public/` |
| Firebase Authentication | Verify ID tokens; authorize members, reviewers and receivers | `cloud_services.py`, `server.py` |
| Cloud Run | Review endpoints, exact-quote validation and current-revision release gate | `Dockerfile`, `server.py`, `review.py` |
| Gemini | Structured semantic review and embeddings; Developer API or configured Vertex path | `review.py` |
| Firestore Native | Transactional revision state and approved 768-dimensional vector memory | `storage.py` |
| Cloud Storage | Optional immutable-by-create evidence archival | `cloud_services.py`, `review.py` |
| BigQuery | Optional operator-run export of aggregate counts | `risk_export.py`, `requirements-analytics.txt` |
| Cloud Build + Artifact Registry | Build, tag and push the image, then deploy a Cloud Run revision | `cloudbuild.yaml` |
| IAM + Secret Manager | Runtime identity, scoped permissions and injected secrets | `docs/DEPLOY.md`, `cloudbuild.yaml` |
| Cloud Logging | Structured request metadata; excludes raw source/handoff text | `server.py`, `review.py`, `cloudbuild.yaml` |

An edit supersedes its prior packet. The release endpoint checks the current revision and its review state; model findings and memory retrieval never bypass that policy. Evidence writes and reviewed-memory indexing have their own failure handling. BigQuery is a separate batch command, not a live event pipeline.

The diagram does not add a VPC, GKE cluster, queue or load balancer to a serverless deployment that does not configure them. Cloud Firestore and Gemini are managed service boundaries, not containers inside an invented private subnet.

## Reproduce or improve

The architecture was developed using MockFlow's [Google Cloud Diagram Creator skill](https://mockflow.com/skills/google-cloud-diagram-creator). Its current MCP exposes a dedicated `render_cloudarchitecture` tool for GCP diagrams; the editable board and topology are linked above. The repository's legible submission export is generated with `scripts/render_architecture.py` using Pillow and the `diagrams` package's Google Cloud and Firebase icon assets.

Follow `docs/DEPLOY.md` to provision the cloud path. Validate identity isolation, secrets, Firestore vector indexing, live Gemini responses and unauthenticated API denial before describing that path as deployed.
