# Deploying the MLOps Portal

How to set up Google Cloud for the portal, configure it, and run it: locally for development,
as one Docker container, or (documented only) on Cloud Run. Placeholders like `<PROJECT_ID>`
stand for your own values; no real IDs are written in this repo.

## 1. Overview

What gets deployed: **one FastAPI app** that serves the built React dashboard at `/` and the API
at `/api/...`, on one port (8000 in development, 8080 in the container).

What it talks to (all through the Google Cloud client libraries):

| Service | Used for |
|---|---|
| Vertex AI | Pipeline runs, Model Registry, endpoints (deploy, undeploy, delete) |
| Cloud Storage | Model files and metadata in `gs://<BUCKET>` |
| Cloud Logging | Reading pipeline logs |
| BigQuery | Billing export (exact costs); request-response logs of endpoints |
| Cloud Build | Building custom predictor images (Model Registry, Method 2) |
| Cloud Monitoring | Active predictions per deployed model (last 60 minutes) |
| Artifact Registry | Stores the custom predictor images (`mlops-repo`) |

**Authentication:** always Application Default Credentials (ADC) on a laptop, or the attached
service account on Cloud Run. **No service account key files, ever** (`.gitignore` also blocks
`*-key.json` and `.env`).

```
   Browser ──► React app (built, served by FastAPI at "/")
                    │  fetch /api/...   (same origin)
                    ▼
   FastAPI (uvicorn) main.py
     ├─ pipelines.py, costs.py, logs.py, models.py, custom_models.py,
     │  deployments.py, endpoints.py
     └─ config.py ◄── config.yaml (mounted, git-ignored)
                  ◄── mock_data.json (mock mode: no Google calls)
          │ ADC / attached service account
          ▼
   Vertex AI · Cloud Storage · Cloud Logging · BigQuery
   Cloud Build · Cloud Monitoring · Artifact Registry
```

## 2. Google Cloud infrastructure

`setup.sh` creates everything once. It is safe to run again: it skips what already exists.

| Resource | Name | What it is for | Used by |
|---|---|---|---|
| APIs | aiplatform, storage, bigquery, logging, artifactregistry, compute, cloudbuild, iam | Turn on the services the portal calls | All modules |
| Cloud Storage bucket | `<PROJECT_ID>-mlops` (in `<REGION>`) | Pipeline files, registered model files and `metadata.json` | Sample pipeline, Module 4 |
| Artifact Registry repo | `mlops-repo` (Docker) | Custom predictor images | Module 4 (Method 2) |
| Service account | `mlops-pipeline-sa` | Pipelines and deployed endpoints run as it (least privilege) | Sample pipeline, Module 5 |
| Service account | `mlops-build-sa` | Cloud Build runs as it when building a Method 2 image | Module 4 (Method 2) |

Run it (needs owner-level rights; it shows the project and asks `y/n` before changing anything):

```bash
gcloud config configurations activate <profile>
bash setup.sh <PROJECT_ID>
```

The region is set inside `setup.sh` (`asia-south1`).

### 2a. If you don't own the project

`setup.sh` does not stop when it is not allowed to enable APIs or grant **project-level** roles:
it prints a message ("Ask the project owner") and carries on. The project owner then applies
these bindings:

```bash
# Pipeline service account: run Vertex AI jobs, write logs, pull our images
for ROLE in roles/aiplatform.user roles/logging.logWriter roles/artifactregistry.reader; do
  gcloud projects add-iam-policy-binding <PROJECT_ID> \
    --member="serviceAccount:mlops-pipeline-sa@<PROJECT_ID>.iam.gserviceaccount.com" \
    --role="$ROLE" --condition=None
done

# Build service account: write build logs
gcloud projects add-iam-policy-binding <PROJECT_ID> \
  --member="serviceAccount:mlops-build-sa@<PROJECT_ID>.iam.gserviceaccount.com" \
  --role="roles/logging.logWriter" --condition=None
```

Resource-level grants that `setup.sh` does itself (only on our bucket and repo):

| Service account | Role | On |
|---|---|---|
| `mlops-pipeline-sa` | `roles/storage.objectAdmin` | `gs://<BUCKET>` only |
| `mlops-build-sa` | `roles/storage.objectViewer` | `gs://<BUCKET>` only |
| `mlops-build-sa` | `roles/artifactregistry.writer` | `mlops-repo` only |

The BigQuery dataset for endpoint request-response logging (`endpoint_logs_dataset`) is created
by someone with `bigquery.datasets.create`:

```bash
bq mk --location=<REGION> <PROJECT_ID>:endpoint_logs
```

Vertex AI then creates the table `request_response_logging` in it by itself.

### 2b. Roles for the person running the portal

The portal calls Google with **your** ADC, so your account needs:

| Role | Needed for |
|---|---|
| Vertex AI User | Modules 1, 4, 5, 6 (pipelines, models, endpoints) |
| Storage Object Admin (on the bucket) | Module 4 (upload model files) |
| Logs Viewer | Module 3 (Log Viewer) |
| BigQuery Job User + BigQuery Data Viewer | Module 2 (billing export query) |
| Service Account User on `mlops-pipeline-sa` | Module 5 (endpoints run as that account) |
| Cloud Build Editor + Artifact Registry Writer | Module 4, Method 2 (build and push the image) |
| Monitoring Viewer (`roles/monitoring.viewer`), or any role with `monitoring.timeSeries.list` | Module 6 (Active Predictions) |
| Service Usage Consumer | All modules (calling the enabled APIs) |

## 3. Configuration

All settings live in `config.yaml` at the repo root. Make it from the template:

```bash
cp config.example.yaml config.yaml
```

| Key | Example | What it does | Module |
|---|---|---|---|
| `project_id` | `"<PROJECT_ID>"` | Project for every Google call | All |
| `region` | `"asia-south1"` | Region of Vertex AI, the bucket and the repo | All |
| `bucket` | `"<PROJECT_ID>-mlops"` | Bucket for model files | 4 |
| `artifact_repo` | `"mlops-repo"` | Artifact Registry repo for custom images | 4 |
| `pipeline_service_account` | `"mlops-pipeline-sa@<PROJECT_ID>.iam.gserviceaccount.com"` | Account deployed models run as | 5 |
| `build_service_account` | `"mlops-build-sa@<PROJECT_ID>.iam.gserviceaccount.com"` | Account Cloud Build runs as | 4 |
| `billing_table` | `""` or `"<BILLING_TABLE>"` | BigQuery billing export table (exact cost) | 2 |
| `pricing` | see the file | Training list prices for estimated cost | 2 |
| `prediction_pricing` | see the file | Endpoint list prices (hourly / daily / monthly cost) | 5, 6 |
| `endpoint_logs_dataset` | `"endpoint_logs"` | BigQuery dataset for request-response logs | 5 |
| `use_mock_data` | `false` | `true` = sample data, no Google calls | All |

**`billing_table`.** Leave it `""` when the project has no BigQuery billing export: Cost
Analysis then shows **estimates** from `pricing` (PRD Approach 2) and says so. To use a real
export, it is one line:

```yaml
billing_table: "<PROJECT>.<DATASET>.gcp_billing_export_resource_v1_<ID>"
```

Use the 'Detailed usage cost' export; we tested with it, and the portal finds a run's rows by its billing label.

**`pricing` / `prediction_pricing`.** On-demand list prices in USD for `asia-south1`, checked on
Google's Vertex AI pricing page. Edit them here when prices or the region change. The deploy form
only offers machine types listed in `prediction_pricing`, so every deployment has a known price.

**`use_mock_data`.** `true` means no Google calls at all: every page shows sample data from
`backend/mock_data.json`. Used for development, CI and as a demo backup.

**`MLOPS_CONFIG`** (environment variable, optional): another path for the config file. The
default is `config.yaml` in the repo root; only Cloud Run sets it (section 7).

`config.yaml` is git-ignored and is never copied into the Docker image (`.dockerignore`); it is
mounted at run time.

## 4. Credentials (ADC)

Normal case:

```bash
gcloud auth application-default login
```

Company Google Workspace accounts where that is blocked ("Access blocked … Google Auth Library",
`access_not_configured`): sign in the gcloud CLI instead, which is allowed, and let it write ADC too:

```bash
gcloud auth login <YOUR_EMAIL> --update-adc --force
```

- Restart the backend afterwards (uvicorn reads the credentials at start).
- Run it again whenever you see "Reauthentication required".
- The ADC file may have no quota project. That is fine: the libraries get the project from
  `config.yaml`.
- Never create service account key files.

## 5. Run locally (development)

Backend, Python 3.11 in a venv made with `uv` (repo root):

```bash
uv venv --python 3.11
uv pip install -r backend/requirements.txt
cp config.example.yaml config.yaml          # then fill in values, or set use_mock_data: true
cd backend && ../.venv/bin/uvicorn main:app --reload --port 8000
```

After editing `config.yaml` or switching ADC, restart uvicorn (`--reload` only watches `.py` files).

Frontend, in a second terminal:

```bash
cd frontend
npm install          # first time only
npm run dev          # open http://localhost:5173
```

Vite proxies `/api` to port 8000, so no CORS setup is needed.

## 6. Run as one container

The `Dockerfile` builds the React app (Node stage), then copies it next to the backend in a
`python:3.11-slim` image. It runs as a non-root user and listens on port 8080. On Linux you may
need `sudo` in front of `docker`.

```bash
docker build -t mlops-portal .
```

Mock mode (no credentials needed). Make `config.mock.yaml` (git-ignored) from the template:

```bash
sed 's/^use_mock_data: false/use_mock_data: true/' config.example.yaml > config.mock.yaml
docker run --rm -p 127.0.0.1:8080:8080 -v "$PWD/config.mock.yaml:/app/config.yaml:ro" mlops-portal
```

Real mode (your `config.yaml` and your ADC file, both mounted read-only):

```bash
docker run --rm -p 127.0.0.1:8080:8080 \
  -v "$PWD/config.yaml:/app/config.yaml:ro" \
  -v "$HOME/.config/gcloud/application_default_credentials.json:/adc.json:ro" \
  -e GOOGLE_APPLICATION_CREDENTIALS=/adc.json \
  mlops-portal
```

Open http://localhost:8080.

Notes:
- The container user is UID 1000, so the ADC file (permissions 600) of a UID-1000 laptop user is
  readable. On a machine with another UID, add `--user "$(id -u)"` to `docker run`.
- `-p 127.0.0.1:8080:8080` publishes the port on this machine only. Plain `-p 8080:8080` listens on
  every network interface, so anyone on the same network could open the portal (it has no login).
- Image size: about 570 MB on disk (about 105 MB compressed).

## 7. Deploy to Cloud Run (documented only)

> This path is **documented, not done** in this project. The demo runs locally.

1. Push the image to Artifact Registry:

   ```bash
   gcloud auth configure-docker <REGION>-docker.pkg.dev
   docker tag mlops-portal <REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/mlops-portal:v1
   docker push <REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/mlops-portal:v1
   ```

2. Create a dedicated portal service account (`<PORTAL_SA>`) and give it the roles from 2b.
   On Cloud Run the attached service account replaces ADC; no key file is needed.

3. Store `config.yaml` as a Secret Manager secret (`portal-config`), mounted as a file at
   `/secrets/config.yaml`, and point `MLOPS_CONFIG` at it. A secret volume replaces the whole
   folder it is mounted into, so mounting it at `/app/config.yaml` would hide `/app/backend`.
   Deploy:

   ```bash
   gcloud run deploy mlops-portal \
     --image <REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/mlops-portal:v1 \
     --region <REGION> \
     --service-account <PORTAL_SA> \
     --port 8080 \
     --no-allow-unauthenticated \
     --set-secrets=/secrets/config.yaml=portal-config:latest \
     --set-env-vars=MLOPS_CONFIG=/secrets/config.yaml
   ```

4. Keep it private (IAM or IAP): the portal can deploy and delete endpoints, which costs money
   and removes resources.

## 8. CI (`.gitlab-ci.yml`)

Two jobs, both in mock mode with **no GCP variables or credentials**:

| Job | Image | What it does |
|---|---|---|
| `frontend` | `node:22-slim` | `npm ci`, lint, production build |
| `backend-tests` | `python:3.11-slim` | installs `backend/requirements.txt`, makes a mock `config.yaml` from `config.example.yaml`, runs `pytest backend sdk -q` |

`backend-tests` has `needs: []`, so both jobs start at once. There is no Docker build in CI (it
would need Docker-in-Docker).

The jobs run on the company's **shared GitLab runners** (instance runners, Docker executor); no
runner tags are needed. If a new project's pipeline shows "pending", enable instance runners for
the project in **Settings → CI/CD → Runners**.

The same commands can also be run locally (from a copy with a mock `config.yaml`, and an empty
gcloud config folder so no credentials can be found):

```bash
mkdir -p /tmp/no-adc-gcloud
env -u GOOGLE_APPLICATION_CREDENTIALS CLOUDSDK_CONFIG=/tmp/no-adc-gcloud .venv/bin/pytest backend sdk -q
npm --prefix frontend run lint
npm --prefix frontend run build
```

To check the file's syntax in GitLab: **Build → Pipeline editor**.

## 9. Costs and clean-up

What costs money:

| Item | Cost |
|---|---|
| Sample pipeline run | about $0.04–0.10 per run |
| Deployed endpoint | billed **per hour even with no traffic**: e2-standard-2 ≈ $0.09/h ≈ $2.22/day per replica |
| Cloud Build (Method 2 image) | $0.006/min after the free tier |
| Storage (bucket, Artifact Registry) | small |

What is free: listing pipelines, models and endpoints, reading logs, registering a model.

**Always undeploy and delete endpoints after a session.** The portal's **Endpoint Management**
does it (Undeploy each model, then Delete endpoint). Then check:

```bash
gcloud ai endpoints list --region=<REGION>     # expect "Listed 0 items."
```
