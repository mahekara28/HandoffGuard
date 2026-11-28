# HandoffGuard

**Evidence before the next agent acts.**

A Gemini-powered review and release gate for agent handoffs. Compare the proposed instruction with its source, inspect cited findings, and release only an approved current revision.

[Watch the 60-second demo](https://mahekara28.github.io/HandoffGuard/) · [Explore the animated workflow](https://mahekara28.github.io/HandoffGuard/demo/) · [Kaggle writeup](docs/KAGGLE_WRITEUP.md) · [Deployment guide](docs/DEPLOY.md)

[![Watch the prototype walkthrough](docs/assets/workflow-preview.gif)](https://mahekara28.github.io/HandoffGuard/assets/handoffguard-demo.mp4)

## The failure we want to catch

> Source: **Keep** the deprecated API alias.
>
> Handoff: **Remove** the deprecated API alias.

The second agent receives a plausible instruction that reverses the requirement. HandoffGuard checks that boundary before the receiving agent gets a releasable packet.

## Review is a workflow, not just a score

1. **Submit:** send the source, proposed handoff, and task reference.
2. **Inspect:** Gemini returns structured findings; local checks verify the quoted evidence.
3. **Decide:** approve, reject, or request clarification. Human approval is the default.
4. **Release:** fetch only an approved current revision. Editing supersedes the prior packet and invalidates its old approval.

Approved decisions can become reviewed memory for later handoffs. Prior context informs the review; it does not bypass the release gate.

## Architecture

![HandoffGuard Google Cloud deployment architecture](docs/assets/gcp-architecture.png)

The local desk uses Python and SQLite. The repository includes configurable Gemini, Cloud Run, Firestore, Firebase, Cloud Storage and BigQuery paths. **The public walkthrough does not claim a live GCP backend.** See the deployment guide for credentials, roles, indexes and verification.

## Prototype evidence

![Actual offline release check in the review desk](docs/assets/release-proof.jpg)

The submission checkout passed **32 offline tests** and the actual desk passed **5/5 release lifecycle checks**. [Recorded check output](docs/assets/release-check.json). The 60-second video is narrated by Mahek and combines a synthetic explanatory workflow with this actual capture. Animation timing is illustrative. Live Gemini accuracy is not established by the offline tests.

[Full-resolution GCP + Firebase architecture](docs/assets/gcp-architecture.png) · [Editable MockFlow diagram](https://app.mockflow.com/ideaboard-demo/f44c06431b0f416d8c02a30f81c7e179) · [Architecture and implementation map](docs/ARCHITECTURE.md)

## Run locally

Use Python 3.11 or newer. The default Gemini model is `gemini-3.8-flash`; override it with `GEMINI_MODEL` when your account uses another available model.

macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py --gemini
```

PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --gemini
```

Open <http://127.0.0.1:8502>. Paste the source and outgoing instruction, load an example, or upload UTF-8 text. Each excerpt accepts up to 14,000 characters.

For unattended Developer API startup, set the key without committing it:

```bash
export GEMINI_API_KEY='replace-me'
export GEMINI_MODEL='gemini-3.8-flash' # optional default
python app.py
```

```powershell
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'API key' -AsSecureString)).Password
$env:GEMINI_MODEL = 'gemini-3.8-flash' # optional default
.\.venv\Scripts\python.exe app.py
```

When both `GEMINI_API_KEY` and an Enterprise/Vertex project are configured, the key selects the Gemini Developer API. For Gemini Enterprise Agent Platform, use `GOOGLE_GENAI_USE_ENTERPRISE=true`, `GOOGLE_CLOUD_PROJECT`, and `GOOGLE_CLOUD_LOCATION`; `VERTEX_PROJECT` remains a compatibility setting.

## Authentication and release safety

- A local server with no Firebase project, review token, or `K_SERVICE` stays open on `127.0.0.1` for development.
- When `HANDOFF_REVIEW_TOKEN` is set, every `/api/*` request except `/api/config` must send it as `X-Review-Token`.
- A Cloud Run process (`K_SERVICE` is set) fails closed if the review token is missing.
- With `HANDOFF_FIREBASE_PROJECT`, Firebase bearer authentication and the member/reviewer allowlists replace the static token flow.
- `/healthz` and the static desk remain public so Cloud Run probes and judges can load them. Release APIs remain protected.
- `HANDOFF_AUTO_RELEASE` defaults off. Keep it `0` on a public demo; human approval is the normal gate.

Do not expose a Cloud Run service with `--allow-unauthenticated` until the API-auth tests pass.

## Demo

The timed walkthrough is in [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md). The shortest fallback is **Tools → Run Gemini demo**; **Tools → Test release flow offline** proves revision and release safety without a key or network call.

To run the two-agent ADK path, install its optional dependency in a separate environment:

```bash
python3 -m venv .venv-adk
source .venv-adk/bin/activate
python -m pip install -r requirements-adk.txt
export HANDOFF_URL='http://127.0.0.1:8502'
export HANDOFF_REVIEW_TOKEN='local-demo-token' # when the server is protected
python adk_demo.py --change
```

The command prints a packet ID and stops so the reviewer can reject the cited contradiction. Submit the prepared correction with the printed command:

```bash
python adk_demo.py --corrects PACKET_ID
```

That process waits at the release gate. Approve the corrected current revision in the desk; only then does the implementer agent receive it.

The clients also support Firebase via `HANDOFF_ID_TOKEN`. For a scoped receiver, set `HANDOFF_RECEIVER_UID` on intake and `HANDOFF_RECEIVER_TOKEN` for receipt. A receiver should not also be a workspace member or reviewer.

## Test

```bash
python -m unittest -v test_workflow
node --check static/desk.js
```

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_workflow
node --check static\desk.js
```

The suite is offline and uses temporary SQLite storage. Live model evaluation is opt-in: set `HANDOFF_LIVE_TEST=1` and run `python -m unittest -v test_gemini_live`. It makes billed model calls and is not run in CI.

## Agent API

| Action | Endpoint |
| --- | --- |
| Submit a source and proposed handoff | `POST /api/reviews` |
| Inspect a review | `GET /api/reviews/{id}` |
| Record a reviewer decision | `POST /api/reviews/{id}/decision` |
| Fetch a trusted desk release | `GET /api/reviews/{id}/release` |
| Fetch an assigned Firebase receiver release | `GET /api/receiver/{id}/release` |

When editing, submit the current packet ID as `revises`. A stale edit returns HTTP 409. Duplicate submissions reuse their result.

## Deploy

[docs/DEPLOY.md](docs/DEPLOY.md) covers Artifact Registry, Cloud Build, Secret Manager, a least-privilege runtime identity, Firestore and its 768-dimensional vector index, Cloud Run probes, and post-deploy auth checks. `cloudbuild.yaml` builds, pushes, and deploys the same Dockerfile.

Useful optional settings:

| Variable | Purpose |
| --- | --- |
| `HANDOFF_EVIDENCE_BUCKET` | Private GCS bucket for approved review evidence |
| `HANDOFF_FIREBASE_PROJECT` / `HANDOFF_FIREBASE_WEB_KEY` | Firebase authentication |
| `HANDOFF_FIREBASE_MEMBERS` / `HANDOFF_FIREBASE_REVIEWERS` | Comma-separated Firebase UID allowlists |
| `HANDOFF_PUBLIC_ORIGIN` | Allowed Firebase Hosting origin |
| `HANDOFF_DB` | Local SQLite path; defaults to the project directory outside the container |
| `HANDOFF_AUTO_RELEASE` | `1` enables controlled auto-release of aligned findings; default is off |

Local reviews use SQLite. Setting `GOOGLE_CLOUD_PROJECT` enables Firestore. Analytics remain optional: install `requirements-analytics.txt` and run `python risk_export.py PROJECT.DATASET` to export aggregate risk counts.
