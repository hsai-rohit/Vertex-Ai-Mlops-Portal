# MLOps Portal for Vertex AI

A single-page MLOps control plane for Google Cloud Vertex AI, built with React and FastAPI.
From one screen you can monitor pipeline runs, see what each run cost, read its structured logs,
register models, deploy them to endpoints with a serving-cost estimate, and safely clean up
endpoints. Pipeline steps log through a small reusable Python SDK.

Infrastructure, IAM, credentials and Cloud Run are covered in **[DEPLOYMENT.md](DEPLOYMENT.md)**.

## Business use case

Today an ML engineer jumps between many Google Cloud Console pages: Vertex AI Pipelines, billing
reports, Cloud Logging, the Model Registry and endpoints. This portal puts pipeline monitoring,
cost analysis, standard logging, model registration, deployment with serving-cost estimates and
safe endpoint clean-up in **one place**.

## The six modules

| Module | What you can do | Backend file(s) | Google service |
|---|---|---|---|
| 1. Pipeline Dashboard | List, search, filter, sort runs; open a run's details | `pipelines.py` | Vertex AI Pipelines |
| 2. Cost Analysis | Estimated and actual cost per run, trends, CSV export | `costs.py`, `billing.py` | BigQuery billing export |
| 3. Logging SDK + Log Viewer | Structured logs from pipeline steps; read, filter, search them | `sdk/mlops_logger.py`, `logs.py` | Cloud Logging |
| 4. Model Registry | Register a model file (Method 1) or a custom predictor (Method 2) | `models.py`, `custom_models.py` | Vertex AI Model Registry, Cloud Storage, Cloud Build, Artifact Registry |
| 5. Model Deployment | Deploy a model version to an endpoint; cost per endpoint | `deployments.py`, `vertex_deploy.py` | Vertex AI Endpoints |
| 6. Endpoint Management | Endpoint details, undeploy models, delete empty endpoints | `endpoints.py`, `vertex_deploy.py` | Vertex AI Endpoints, Cloud Monitoring |

Backend files are in `backend/`; each module also has one section file in `frontend/src/sections/`.

## Architecture

```
   Browser ──► React app (App.jsx swaps sections, no router)
                  │ fetch /api/...
                  ▼
   FastAPI (backend/main.py + one file per module)
                  │ ADC / attached service account
                  ▼
   Vertex AI · Cloud Storage · Cloud Logging · BigQuery · Cloud Build · Cloud Monitoring

   Pipeline step ──► mlops_logger (SDK) ──► JSON line on stdout ──► Cloud Logging
```

Key design points:
- **The backend is the only door to Google.** The browser never calls Google APIs directly.
- **ADC, no key files.** Locally you use your own login; on Cloud Run, an attached service account.
- **Config-driven.** Project, region, bucket, service accounts and prices live in `config.yaml`.
- **Mock mode.** `use_mock_data: true` serves `backend/mock_data.json` and makes no Google calls.
- **One module = one backend file + one frontend section**, so each part is easy to find.

## Quick start in mock mode (no Google account needed)

From a fresh clone, at the repo root:

```bash
uv venv --python 3.11
uv pip install -r backend/requirements.txt
sed 's/^use_mock_data: false/use_mock_data: true/' config.example.yaml > config.yaml
cd backend && ../.venv/bin/uvicorn main:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite forwards `/api` to the backend on port 8000.

**Or as one container** (frontend and API together on port 8080):

```bash
sed 's/^use_mock_data: false/use_mock_data: true/' config.example.yaml > config.mock.yaml
docker build -t mlops-portal .
docker run --rm -p 127.0.0.1:8080:8080 -v "$PWD/config.mock.yaml:/app/config.yaml:ro" mlops-portal
```

Open http://localhost:8080.

## Setup with a real Google Cloud project

1. Create the bucket, Artifact Registry repo and service accounts:
   `bash setup.sh <PROJECT_ID>` ([DEPLOYMENT.md section 2](DEPLOYMENT.md#2-google-cloud-infrastructure)).
2. If you don't own the project, ask the owner to apply the role bindings in
   [section 2a](DEPLOYMENT.md#2a-if-you-dont-own-the-project); check your own roles in
   [section 2b](DEPLOYMENT.md#2b-roles-for-the-person-running-the-portal).
3. `cp config.example.yaml config.yaml` and fill in your values
   ([section 3](DEPLOYMENT.md#3-configuration)).
4. Sign in for ADC: `gcloud auth application-default login`. On a company Workspace account where
   that is blocked: `gcloud auth login <YOUR_EMAIL> --update-adc --force`
   ([section 4](DEPLOYMENT.md#4-credentials-adc)).
5. Restart the backend so it picks up the new config and credentials.

## Usage guide

Pick a section in the left menu; the main area changes without leaving the page.

### Pipeline Dashboard
Search by name, filter by status and date, sort any column and press Refresh. Click a run to see
its parameters, its tasks (status, machine type, runtime) and links to its logs in Cloud Logging.

### Cost Analysis
Pick a run. The **estimated** cost (compute, accelerator, storage) is always shown, from the prices
in `config.yaml`. The **actual** cost, the difference and the % error appear only when
`billing_table` is set. Below are daily and monthly trends and cost per pipeline, with CSV export.

### Log Viewer
Pick a run to see its recent log entries. Filter by task and minimum severity, or search the
messages. Click a row to see its structured JSON payload (and stack trace). "Open in Cloud
Logging" opens the same logs in the Console.

### Model Registry
**Method 1 (model file):** upload a `.pkl` / `.joblib` and fill in the metadata. The form lists all
seven PRD frameworks, but Method 1 registers only Scikit-Learn and XGBoost, because only those
have Google prebuilt serving containers that load `.pkl` / `.joblib` files. For the other five it
answers with a clear message to use Method 2. Uploads are **never unpickled** on the server (the file is checked
without loading it), and a registered version can't be overwritten.

**Method 2 (custom predictor):** upload `predictor.py` (with top-level `load(artifacts_dir)` and
`predict(model, instances)`), a `requirements.txt` with exact `==` pins, and the model file.
Leave the image empty and Cloud Build builds one, or give your own Artifact Registry image.
A working sample is in [examples/custom_model/](examples/custom_model/).

### Model Deployment
Choose the model, then the version, then type an endpoint name (new or existing). Set the machine
type, replicas, autoscaling, optional GPU, traffic split, service account and request-response
logging, then press Deploy. The deployment starts, then the page polls its status; Vertex AI
needs about 10–20 minutes. The table shows every endpoint with its estimated hourly, daily and
monthly cost. **Endpoints are billed per hour even with no traffic.**

### Endpoint Management
Open an endpoint's details: deployed models, traffic split, cost and active predictions (last
60 minutes). Undeploy a model (the dialog shows the new traffic split for the models that stay).
Delete an endpoint only when it has no models left. Each action asks you to **type the endpoint
name** to confirm.

## Logging SDK

Install it into any Python environment:

```bash
pip install ./sdk          # package mlops-logger, then: import mlops_logger
```

Use it inside a KFP component (shortened from `pipelines/sample_pipeline.py`):

```python
@dsl.component(base_image=BASE_IMAGE, embedded_artifact_path=SDK_FILE)
def load_data(dataset: Output[Dataset], log_level: str, job_resource_name: str,
              run_id: str, task_name: str, task_id: str, project_id: str):
    import mlops_logger
    mlops_logger.initialize_logger(                    # once per step
        component_name="load_data", task_name=task_name, task_id=task_id,
        job_resource_name=job_resource_name, pipeline_run_id=run_id,
        pipeline_name="sample-training-pipeline", project_id=project_id, level=log_level)
    try:
        ...
        mlops_logger.log_info("Loaded iris dataset", rows=len(table))
        mlops_logger.log_warning("Something looks odd")  # example: the real warning is in train_model
    except Exception:
        mlops_logger.log_exception("Loading data failed")   # ERROR + stack trace
        raise
```

Every entry is one JSON line with: `severity`, `message`, `gcp` (project, region),
`pipeline` (name, run ID, job ID, template, experiment), `component` (name, ID, task),
`execution` (timestamp, log level, duration, container image), `correlation` (correlation ID,
trace ID, request ID), `metadata` (your own key/values) and, for exceptions, `stack_trace`.
Vertex AI sends stdout to Cloud Logging, where the Log Viewer reads it back.

**Delivery.** The sample pipeline copies `sdk/mlops_logger.py` into each step with KFP's
`embedded_artifact_path` (needs `kfp>=2.17.3`). In production, publish the package to an Artifact
Registry Python repo and install it with `packages_to_install` + `pip_index_urls`, or bake it
into a shared base image.

**Sample pipeline** (needs a real `config.yaml`; **each command starts a paid run**):

```bash
uv pip install -r pipelines/requirements.txt
.venv/bin/python pipelines/sample_pipeline.py                 # normal run
.venv/bin/python pipelines/sample_pipeline.py --fail          # run that fails on purpose
.venv/bin/python pipelines/sample_pipeline.py --debug         # also write DEBUG logs
.venv/bin/python pipelines/sample_pipeline.py --fail --debug  # failing run with DEBUG logs
.venv/bin/python pipelines/sample_pipeline.py --name churn-training-pipeline  # same steps under another name
```

## Tests and CI

**200+ tests** (backend and SDK): unit tests of the rules and maths, mock-mode API tests for
every module, and a test that mock mode works with no Google credentials at all. None of them
call Google.

```bash
.venv/bin/pytest backend sdk -q
npm --prefix frontend run lint
npm --prefix frontend run build
```

[.gitlab-ci.yml](.gitlab-ci.yml) runs the same checks in mock mode with no credentials (a
`frontend` job and a `backend-tests` job). It runs on the company's shared GitLab runners
(Docker executor); the same commands can also be run locally. Details: [DEPLOYMENT.md section 8](DEPLOYMENT.md#8-ci-gitlab-ciyml).

## Sample configuration files

| File | What it is |
|---|---|
| [config.example.yaml](config.example.yaml) | Every setting with placeholder values; copy it to `config.yaml` |
| `config.mock.yaml` | Made from the example with the `sed` line above; for the mock container (git-ignored) |
| [backend/mock_data.json](backend/mock_data.json) | Sample data for mock mode; all IDs are fake |
| [examples/custom_model/](examples/custom_model/) | Sample Method 2 predictor (LightGBM iris model) |

## Repository layout

```
backend/           FastAPI app: main.py, one file per module, config.py, mock_data.json, tests/
frontend/          React + Vite app: App.jsx, api.js, format.js, sections/ (one per module)
sdk/               mlops_logger.py (logging SDK), its tests, pyproject.toml
pipelines/         sample_pipeline.py (3-step KFP pipeline that uses the SDK)
serving/           server.py: prediction server inside Method 2 images
examples/          custom_model/: sample predictor for Method 2
docs/              DEV_NOTES.md: build log, connections map, test records
setup.sh           One-time Google Cloud setup (bucket, repo, service accounts, roles)
config.example.yaml  All settings, with placeholders
Dockerfile         One container: built frontend + API on port 8080
.gitlab-ci.yml     Lint, build and mock-mode tests
DEPLOYMENT.md      Infrastructure, IAM, credentials, container, Cloud Run, CI
```

## Costs

Pipeline runs and Cloud Build builds cost a few cents; **deployed endpoints are billed per hour
even with no traffic**. Undeploy endpoints after every session
([DEPLOYMENT.md section 9](DEPLOYMENT.md#9-costs-and-clean-up)).
