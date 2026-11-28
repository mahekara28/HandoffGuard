# HandoffGuard: evidence before the next agent acts

**Subtitle:** A Gemini-powered review and release gate for multi-agent handoffs and shared memory.

**Track:** Gemini 4 Sprints. Theme: Open Innovation.

- **Public repository:** https://github.com/mahekara28/HandoffGuard
- **Public project walkthrough:** https://mahekara28.github.io/HandoffGuard/
- **Public 60-second demo video:** https://mahekara28.github.io/HandoffGuard/assets/handoffguard-demo.mp4
- **Interactive architecture and workflow:** https://mahekara28.github.io/HandoffGuard/demo/

## The problem

An agent can finish its task correctly and still pass the wrong instruction to the next agent. “Keep the deprecated API alias” becomes “Remove the deprecated API alias.” The handoff sounds plausible, but it reverses a constraint that existing clients depend on.

A transcript archive does not prevent that action. An old approval does not authorize a changed instruction. We built HandoffGuard to make the boundary between agents explicit: compare the proposed handoff, show the evidence, and require approval of the current revision before release.

## What we built

HandoffGuard is a Python review service with a browser review desk, a revisioned store, and an agent-facing release API. A producer submits the original instruction, the proposed handoff, and a task reference. The service returns an evidence-backed report for human review.

The reviewer can approve, reject, or request clarification. Editing creates a new revision. That supersedes the old packet, so an earlier approval cannot silently carry over. A receiving agent can fetch only an approved current revision; rejected or superseded packets remain held.

The prototype also includes clients for a two-agent Google ADK workflow and Context Relay. These demonstrate where an orchestration system can stop and wait for a reviewed handoff.

## How Gemini fits

Gemini compares the meaning of the source and outgoing handoff and returns structured findings, including conflicts, missing requirements, unclear instructions, and off-task actions. Each finding cites source and handoff text. The service validates those quotes as exact substrings of the submitted material before using them as evidence. A quoted finding makes the review inspectable; it does not make the model infallible.

Recognized credential patterns and instruction-override attempts are blocked locally before model and evidence-storage calls. The most serious verified finding determines an ordinal triage recommendation. This score is a review aid, not a calibrated probability of harm.

Approved decisions can be embedded and stored as reviewed memory. Relevant prior decisions provide context for later handoffs without replacing evidence from the current texts. Model and embedding availability must be verified in the configured Gemini account. Human approval remains the default.

## Architecture

The local prototype uses Python and SQLite. The repository provides a Dockerfile, Cloud Build configuration, and deployment instructions for Cloud Run. Gemini can be accessed through the configured Developer API or enterprise/Vertex path. Firestore supports cloud revision storage and approved vector memory. Firebase Hosting and Auth can provide the public desk and identity boundary. Cloud Storage evidence archives and BigQuery aggregate exports are optional.

![HandoffGuard GCP and Firebase architecture](https://mahekara28.github.io/HandoffGuard/assets/gcp-architecture.png)

[Open the full-resolution diagram](https://mahekara28.github.io/HandoffGuard/assets/gcp-architecture.png) · [Editable MockFlow GCP board](https://app.mockflow.com/ideaboard-demo/f44c06431b0f416d8c02a30f81c7e179)

The diagram separates the verified GitHub Pages and local prototype from the configured cloud path. Cloud Build builds the container, Artifact Registry holds versioned images, and Cloud Run uses a dedicated IAM identity and injected Secret Manager values. Firebase verifies reviewer identity before the API applies role and revision checks. Firestore stores revision state and approved vector memory; optional Cloud Storage archives evidence and the BigQuery exporter writes aggregate counts. Cloud Logging receives structured metadata rather than raw handoff text. These are deployment configurations and code paths, not evidence of a completed cloud rollout.

This is a supported deployment architecture, not a claim that all of those services are running in the public walkthrough. The public project page hosts the demonstration and source links; the review service requires credentials and a local or cloud deployment.

## What the demonstration proves

The one-minute video uses a synthetic keep/remove example to explain the review workflow. It includes an actual capture of the review desk executing its offline release lifecycle test:

1. An approved first revision can be released.
2. A changed instruction is flagged by the deterministic fixture.
3. The old approval stops working.
4. The rejected instruction remains held.
5. Only the corrected, approved third revision is released.

All five checks passed. The automated offline suite passed 32 tests on the submission checkout. These results validate the tested release lifecycle and API behavior. They do not measure Gemini accuracy or cloud performance. No live model result is fabricated in the video.

## Why this matters

The useful unit of trust is the current reviewed handoff, not an entire conversation or an old approval. Separating the semantic recommendation from the release policy makes that distinction enforceable. Teams can inspect why a packet was flagged and prevent a stale approval from authorizing a later edit.

## Limitations and next steps

Gemini may miss a contradiction or produce an incomplete finding. Local credential detection is pattern based and cannot identify every sensitive value. The prototype needs a broader live evaluation set, testing across longer transcripts, and deployment validation with real identity boundaries. We also want to expand agent integrations and measure reviewer effort.

HandoffGuard is a working prototype of the release boundary, with configurable model and cloud integrations. The next step is to evaluate the semantic reviewer as carefully as the deterministic gate.
