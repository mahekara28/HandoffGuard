# Deploy HandoffGuard to Cloud Run

This path keeps the HTML desk publicly loadable while protecting the API with `HANDOFF_REVIEW_TOKEN`. Complete the Phase 0 auth tests before using `--allow-unauthenticated`.

The commands use `us-central1`, matching `firebase.json`. Run them from Cloud Shell or another authenticated shell with a current Google Cloud CLI.

## 1. Configure the project

```bash
export PROJECT_ID='your-project-id'
export REGION='us-central1'
gcloud config set project "$PROJECT_ID"
gcloud config set run/region "$REGION"

gcloud services enable \
  run.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  secretmanager.googleapis.com \
  firestore.googleapis.com \
  storage.googleapis.com
```

Enable `aiplatform.googleapis.com` only when using Gemini Enterprise Agent Platform instead of an AI Studio key.

Create the Native mode database once if the project does not already have `(default)`:

```bash
gcloud firestore databases create \
  --database='(default)' \
  --location="$REGION" \
  --type=firestore-native
```

Create the Artifact Registry repository:

```bash
gcloud artifacts repositories create handoffguard \
  --repository-format=docker \
  --location="$REGION" \
  --description='HandoffGuard images'
gcloud auth configure-docker "$REGION-docker.pkg.dev"
```

## 2. Store credentials in Secret Manager

Read values without writing them to a source file:

```bash
read -rsp 'Gemini API key: ' GEMINI_SECRET; echo
printf '%s' "$GEMINI_SECRET" | gcloud secrets create gemini-api-key --data-file=-
unset GEMINI_SECRET

read -rsp 'Review token: ' REVIEW_SECRET; echo
printf '%s' "$REVIEW_SECRET" | gcloud secrets create handoff-review-token --data-file=-
unset REVIEW_SECRET
```

For existing secrets, add a new version instead:

```bash
printf '%s' 'replacement-value' | gcloud secrets versions add SECRET_NAME --data-file=-
```

Never put either value in the Dockerfile, repository, `cloudbuild.yaml`, or `--set-env-vars`. For stable production rollouts, pin numeric secret versions instead of `latest`.

## 3. Create the runtime identity

```bash
gcloud iam service-accounts create handoffguard \
  --display-name='HandoffGuard Cloud Run'
export RUNTIME_SA="handoffguard@$PROJECT_ID.iam.gserviceaccount.com"

for SECRET in gemini-api-key handoff-review-token; do
  gcloud secrets add-iam-policy-binding "$SECRET" \
    --member="serviceAccount:$RUNTIME_SA" \
    --role='roles/secretmanager.secretAccessor'
done

gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$RUNTIME_SA" \
  --role='roles/datastore.user'
```

If evidence archival is enabled, grant `roles/storage.objectAdmin` on that one bucket, not the whole project:

```bash
gcloud storage buckets add-iam-policy-binding gs://YOUR_EVIDENCE_BUCKET \
  --member="serviceAccount:$RUNTIME_SA" \
  --role='roles/storage.objectAdmin'
```

For Enterprise/Vertex model access, grant the runtime identity only the documented model-invocation role required by your project and set `GOOGLE_GENAI_USE_ENTERPRISE=true` and `GOOGLE_CLOUD_LOCATION`. The API-key deployment below takes precedence when both are configured.

## 4. Create the reviewed-memory vector index

Approved decisions use `gemini-embedding-2` with `output_dimensionality=768`. Create the matching Firestore index before the first cloud vector query:

```bash
gcloud firestore indexes composite create \
  --collection-group=handoff_memory \
  --query-scope=COLLECTION \
  --field-config=field-path=embedding,vector-config='{"dimension":"768","flat":"{}"}' \
  --database='(default)'
```

Index creation is asynchronous and may take several minutes. Do not change the embedding model without re-embedding all records; `gemini-embedding-001` and `gemini-embedding-2` do not share a vector space.

## 5. Deploy from source

Cloud Run uses the Dockerfile and injects `PORT`. The startup and liveness probes call the unauthenticated `/healthz` endpoint.

```bash
gcloud run deploy handoffguard \
  --source=. \
  --region="$REGION" \
  --service-account="$RUNTIME_SA" \
  --set-secrets=GEMINI_API_KEY=gemini-api-key:latest,HANDOFF_REVIEW_TOKEN=handoff-review-token:latest \
  --set-env-vars=GEMINI_MODEL=gemini-3.8-flash,GOOGLE_CLOUD_PROJECT="$PROJECT_ID",HANDOFF_AUTO_RELEASE=0 \
  --allow-unauthenticated \
  --startup-probe=httpGet.path=/healthz,httpGet.port=8080,periodSeconds=10,failureThreshold=12,timeoutSeconds=3 \
  --liveness-probe=httpGet.path=/healthz,httpGet.port=8080,periodSeconds=30,failureThreshold=3,timeoutSeconds=3
```

`--allow-unauthenticated` makes the desk reachable to judges; it does not make `/api/*` public. The application must return 401/403 for anonymous API calls. Keep `HANDOFF_AUTO_RELEASE=0` for the public demo.

## 6. Deploy with Cloud Build

`cloudbuild.yaml` tags images with `$BUILD_ID`, which is available for both manual builds and triggers. Give the active Cloud Build identity permission to push this repository, deploy Cloud Run, and act as the runtime identity:

```bash
export BUILD_SA="$(gcloud builds get-default-service-account --region="$REGION")"

gcloud artifacts repositories add-iam-policy-binding handoffguard \
  --location="$REGION" \
  --member="serviceAccount:$BUILD_SA" \
  --role='roles/artifactregistry.writer'

gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$BUILD_SA" \
  --role='roles/run.admin'

gcloud iam service-accounts add-iam-policy-binding "$RUNTIME_SA" \
  --member="serviceAccount:$BUILD_SA" \
  --role='roles/iam.serviceAccountUser'

gcloud builds submit --region="$REGION" --config=cloudbuild.yaml .
```

Projects may use the legacy Cloud Build service account or the default Compute Engine account. `gcloud builds get-default-service-account` avoids guessing; inspect organization policy before granting roles.

## 7. Verify the deployed boundary

```bash
export SERVICE_URL="$(gcloud run services describe handoffguard --region="$REGION" --format='value(status.url)')"

curl -fsS "$SERVICE_URL/healthz"
curl -i "$SERVICE_URL/api/reviews" # must be 401 or 403

read -rsp 'Review token: ' REVIEW_TOKEN; echo
curl -fsS \
  -H "X-Review-Token: $REVIEW_TOKEN" \
  "$SERVICE_URL/api/reviews"

curl -fsS -X POST \
  -H 'Content-Type: application/json' \
  -H "X-Review-Token: $REVIEW_TOKEN" \
  -d '{}' \
  "$SERVICE_URL/api/self-test"
unset REVIEW_TOKEN
```

Then open `$SERVICE_URL`, enter the review token, and run the offline self-test. A real submit should show the configured model, token usage, latency, and cited evidence without exposing the key.

## Firebase and Hosting alternative

Firebase authentication can replace the static review-token flow. Set `HANDOFF_FIREBASE_PROJECT`, `HANDOFF_FIREBASE_WEB_KEY`, and trimmed comma-separated `HANDOFF_FIREBASE_MEMBERS` / `HANDOFF_FIREBASE_REVIEWERS` allowlists. A receiving UID should not also be a member or reviewer. When Firebase Hosting rewrites to Cloud Run, keep service `handoffguard` in `us-central1` and set `HANDOFF_PUBLIC_ORIGIN` to the Hosting origin.

## Operational checks

- Cloud Run does not use Dockerfile `HEALTHCHECK`; keep service-level probes configured.
- Structured logs must never include source text, handoff text, tokens, or secrets.
- Firestore must exist before `GOOGLE_CLOUD_PROJECT` selects the cloud backend.
- A leaked review token permits billed demo/review calls; rotate it in Secret Manager and deploy a new revision.
- Evidence and reviewed-memory writes are accelerators. A failure must not bypass the release gate.
