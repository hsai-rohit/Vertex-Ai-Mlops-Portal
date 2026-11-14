# Development notes: MLOps Portal for Vertex AI

These notes record what has been built, part by part, so the project can be studied
without walking through every commit. Everything here comes from the repo itself:
`git log`, `git show`, the current code, `H_Sai_Rohit.md` (the PRD) and `CLAUDE.md`.
Where the repo doesn't say *why*, the answer comes from Rohit's own notes and is marked
"(from qa-prep.md)" or "(from build plan)". If neither has it, the text says
**(reason not recorded, confirm with Rohit)**. Section 6 records every test and check,
with real outputs re-run on 30 Oct 2026 (31 Oct 2026 for Part 3a, 1 Nov 2026 for Parts 3b and 4a, 3 Nov 2026 for Parts 4b, 5 and 6, 4 Nov 2026 for Parts 7, 1d and 1e, 6 Nov 2026 for Part 8a, 12 Nov 2026 for Part 9, 13 Nov 2026 for the Part 9 follow-up).

Placeholders are used instead of real values: `<PROJECT_ID>`, `<PROJECT_NUMBER>`,
`<BUCKET>` (= `<PROJECT_ID>-mlops`), `<BILLING_TABLE>`, `<JOB_ID>`, `<RUN_ID>`, `<TASK_ID>`,
`<OWNER_EMAIL>` (the owner typed into the Model Registry form), `<BUILD_ID>` (a Cloud Build
build ID), `<REGION>` (the portal's region in `config.yaml`), `<COMPANY_ACCOUNT>` (the company
gcloud account), `<ENDPOINT_ID>` (a Vertex AI endpoint's numeric ID), `<LGBM_DEPLOYED_MODEL_ID>` / `<IRIS_DEPLOYED_MODEL_ID>` (the deployed model IDs of `lgbm-iris` and `iris-classifier` on it). The real values live only in `config.yaml`, which is git-ignored.

Covers parts **0a–7**: 92 commits, from `0a17f36` to `35d664b` (82 up to `a43239f`; then the
three `6:` notes commits and seven `7:` commits), plus the `7: dev notes` commit (0a–2b in 30 commits up to
`423196c`, then four `0f:` notes commits, four `3a:` code commits, two `3a:` notes commits,
eight `3b:` code commits, two `3b:` notes commits, five `4a:` code commits, two `4a:` notes
commits, seven `4b:` code commits, one `4b:` notes commit, eight `5:` code commits, the `5: dev
notes` commit `22f2837` and the `5:` CLAUDE.md placeholder fix `2e45a0c`, five `6:` code commits,
and the GitLab starter commit `bcaebd3` with its `0g:` merge `2761454`, whose section is "Part 0g"). The Part 5 section includes the real deploy (piece 7, 3 Nov 2026), the Part 6 section the
real undeploy and delete (3 Nov 2026). Part 1d (the PRD's optional execution graph) was built after
Part 7, once the deadline moved to 16 Nov: code commits `cdda664` and `327313f`, then `1d: dev notes`.
Part 1e (unit tests for the Module 1 run and step mapping, tests only) followed: `6bc951f`, then `1e: dev notes`.
Part 8a (the fixes Rohit approved after a read-only audit on 6 Nov) followed: nine small commits, `0c7a203` … `bb5686b`, then `8a: dev notes`.
Part 9 (Rakesh's PoC feedback of 12 Nov: run database with paging, more pipelines, cost per pipeline, cost proof) came last: four commits `d8d999a` … `37bbfbc`, then `9: dev notes`. Follow-up on 13 Nov: `78cce68` (9b, Refresh no longer skips a run created in the same second as the newest stored one), `b4aa36e` (CLAUDE.md: code freeze 15 Nov, panel demo 18 Nov) and Rohit's 30 runs (6.4 item 50), then `9b: dev notes: same-second fix and the 30 runs`.

---

## 1. Project at a glance

### What the portal does
A one-page web app for MLOps engineers working on Google Cloud Vertex AI. You pick a
section in the left menu and the main area changes, without leaving the page. So far
you can:

- see every Vertex AI pipeline run in the project, with all 14 PRD columns, and
  search, filter, sort and refresh the list (Module 1);
- click a run to see its parameters, its steps (status, machine type, runtime) and
  links to its logs in Cloud Logging (Module 1);
- see a run's **estimated** cost from a pricing table, and its **exact** cost from the
  BigQuery billing export, with the difference and % error (Module 2);
- see daily and monthly cost trends and cost per pipeline, and export CSV files
  (Module 2);
- pick a run and read its recent Cloud Logging entries (run level and every step), filter
  them by task and minimum severity, search the messages, open one entry's structured JSON
  payload, and jump to the same logs in Cloud Logging (Module 3, Log Viewer).

- register a `.pkl` / `.joblib` model file in Vertex AI Model Registry with all 12 PRD
  metadata fields, see each step's status, and list the registered models (Module 4,
  Method 1). The file is checked without ever being loaded on the server.
- register a model with a **custom predictor** (`predictor.py` + `requirements.txt` + a model
  artifact, optionally your own container image): the portal checks the files without running
  them, builds the serving image with Cloud Build (or uses yours) and registers a Vertex AI custom
  container model (Module 4, Method 2).
- deploy a registered model version to a new or existing Vertex AI endpoint with the PRD's 11
  settings (machine, replicas, autoscaling, GPU, traffic split, service account, region,
  request-response logging), watch the deployment's progress, and see every endpoint with its
  deployed models and its estimated hourly / daily / monthly cost (Module 5; deployed for real on
  3 Nov, piece 7).
- manage endpoints: list them, open one to see its deployed models, traffic split, cost and
  active predictions (Cloud Monitoring, last 60 minutes), undeploy a model (the models that stay
  get the traffic) and delete an empty endpoint, each behind a confirmation that needs the exact
  endpoint name (Module 6).

Pipeline steps can log through the **logging SDK** (`sdk/mlops_logger.py`, Module 3): one
structured JSON line per call, which Vertex AI sends to Cloud Logging, where the Log Viewer
reads it back.

A **mock mode** (`use_mock_data: true` in `config.yaml`) shows sample data from
`backend/mock_data.json` instead of calling Google Cloud.

### PRD modules: done and pending
| PRD module | State | Where |
|---|---|---|
| 1. Vertex AI Pipeline Dashboard | Done, including the optional execution graph (Part 1d); since Part 9 runs are read from a local SQLite database with paging, and Refresh fetches only new and unfinished runs | `backend/pipelines.py`, `run_store.py`, `run_sync.py`, `sections/PipelineDashboard.jsx`, `PipelineTable.jsx`, `PipelineToolbar.jsx`, `PipelineDetails.jsx`, `PipelineGraph.jsx` |
| 2. Pipeline Cost Analysis | Done, with partial points listed in the PRD checklist (section 7); Part 9 added the estimated cost per pipeline and `docs/COST_PROOF.md` | `backend/costs.py`, `backend/billing.py`, `run_sync.py` (cost per pipeline), `sections/CostAnalysis.jsx` + 5 display files |
| 3. Production Logging SDK + viewer | Done: SDK (Part 3a) and Log Viewer (Part 3b) | `sdk/mlops_logger.py`, used by `pipelines/sample_pipeline.py`; viewer: `backend/logs.py`, `sections/LogViewer.jsx` + 4 display files |
| 4. Model Registration | Done: Method 1 (upload `.pkl` / `.joblib`), metadata, framework list and workflow (Part 4a); Method 2 (custom predictor, requirements, optional image; Part 4b) | `backend/models.py`, `model_files.py`, `model_metadata.py`, `custom_models.py`, `custom_model_files.py`, `custom_image.py`, `serving/server.py`, `sections/ModelRegistry.jsx` + 4 display files |
| 5. Model Deployment | Done (Part 5): deploy form, dashboard and cost per endpoint; deployed for real on 3 Nov (piece 7: two models at 50 / 50, predictions and logging rows checked, then removed) | `backend/deployment_rules.py`, `deployment_rows.py`, `deployments.py`, `vertex_deploy.py`, `sections/ModelDeployment.jsx` + 4 display files |
| 6. Endpoint Management | Done (Part 6): list, details with active predictions, undeploy with the new split, delete when empty, typed-name confirmation; checked for real on 3 Nov (two models undeployed from the portal, endpoint deleted) | `backend/endpoints.py` (+ `deployment_rules.py`, `deployment_rows.py`, `vertex_deploy.py`), `sections/EndpointManagement.jsx` + 5 files |

### Tech stack: what each piece is for
"Why" uses what the PRD, `CLAUDE.md` or a code comment says. Where they say nothing
about why it beat other options, that is marked.

| Tool | What it does for us | Why chosen |
|---|---|---|
| React | Builds the page out of components (`App.jsx`, `sections/*.jsx`) | PRD: "Frontend: React (or equivalent SPA framework)". |
| Vite | Dev server and build tool (`npm run dev`, `vite build`) | Its dev proxy sends `/api` to FastAPI, so "the browser only talks to one server and we don't need CORS" (`vite.config.js`). Why Vite: fast dev server with instant reload and simple setup; its built-in proxy sends `/api` calls to FastAPI without CORS errors. Create React App is no longer recommended, and Next.js adds server rendering and routing that a single-page dashboard doesn't need (from Rohit). |
| Material UI (MUI) | Ready-made table, dialog, chip, card, drawer, text field and button components; `CssBaseline` resets browser styles | Listed in `CLAUDE.md` Stack. Why MUI: the PRD needs tables, filters, dialogs, status chips and date pickers, and MUI has them ready-made, so no custom CSS under a tight deadline and a consistent look. Tailwind or plain CSS would mean building those components myself (from Rohit). |
| Recharts | Daily / monthly bar charts in `CostTrends.jsx` (added in `423196c`) | Listed in `CLAUDE.md` Stack from 0a. Why Recharts: charts are plain React components, so the daily / monthly bar charts are a few lines. Chart.js needs a wrapper and D3 is too low-level for simple bar charts (from Rohit). |
| FastAPI | Backend web framework; each route is a plain Python function | PRD: "Backend: Python (FastAPI preferred)". |
| uvicorn | Runs the FastAPI app on port 8000 | `backend/requirements.txt` comment. |
| Google Cloud client libraries | `google-cloud-aiplatform` (Vertex AI), `google-cloud-bigquery` (billing export), `google-cloud-logging` (Log Viewer reads, since 3b), `google-cloud-storage` (model files and `metadata.json`, since 4a), `google-cloud-build` (builds Method 2 images, since 4b); `aiplatform` also registers models (`Model.upload`, `Model.list`) and, since Part 5, lists model versions and endpoints and creates endpoints; its low-level `aiplatform_v1.EndpointServiceClient` starts a deployment (`deploy_model`) and reads its operation (`get_operation`), and since Part 6 reads one endpoint (`get_endpoint`), undeploys (`undeploy_model`) and deletes (`delete_endpoint`); `google-cloud-monitoring` (since Part 6) reads the `prediction_count` metric | "One library per service we call" (`backend/requirements.txt`). |
| Pydantic (comes with FastAPI) | `DeployRequest`, the JSON body of `POST /api/deployments` (Part 5) | FastAPI checks the field types, so "a text replica count gets a 422" (`deployments.py`); no extra package |
| python-multipart | Lets FastAPI read file uploads and form fields (`File`, `Form`) in `POST /api/models` (4a) | `backend/requirements.txt` comment; FastAPI refuses `File` / `Form` routes without it. |
| Cloud Build + Artifact Registry (4b) | Cloud Build builds a Method 2 serving image from a build context in GCS and pushes it to the `mlops-repo` Docker repository | Decision D1 in Part 4b: no Docker daemon, docker login or large push from the portal machine; ~$0.006 per one-minute build, 2,500 free build-minutes a month |
| PyYAML | Reads `config.yaml` (`yaml.safe_load`) | All settings live in `config.yaml` (`CLAUDE.md`). |
| pytest + httpx | Unit tests and mock-mode API tests (`TestClient` needs httpx) | `CLAUDE.md` Stack; httpx comment in `backend/requirements.txt`. |
| oxlint | Lints the frontend (`npm --prefix frontend run lint`) | It came with the Vite React template as its linter (from build plan). |
| Application Default Credentials (ADC) | Google libraries find the login automatically; no key file in code | PRD: "Authentication: Google Cloud IAM / Application Default Credentials"; `CLAUDE.md`: "no key files in the code". |

### Alternatives we did not use
| Not used | Used instead | Why (from the repo) |
|---|---|---|
| React Router | `App.jsx` keeps `selectedSection` in React state and shows that section | `CLAUDE.md`: "Single-page dashboard: App.jsx swaps sections with React state. No router." PRD: navigate "without leaving the page". |
| axios | Plain `fetch` in `api.js`, with our own `response.ok` check | `CLAUDE.md` Stack says "plain fetch"; `api.js` comment: fetch does not fail on HTTP errors, so we check ourselves. Why fetch, not axios: built into the browser, no extra dependency; only a few calls, all in `api.js`; axios extras like interceptors aren't needed (from Rohit). |
| Always calling GCP | Mock mode (`use_mock_data`) | "So the demo works without calling GCP" (`pipelines.py`); tests run "No Google Cloud calls" (`test_costs_api.py`). |
| CORS middleware in FastAPI | Vite proxy | `main.py`: "No CORS setup needed: the Vite dev server proxies /api to port 8000." |
| Service account key files | ADC | `CLAUDE.md`; `.gitignore` also blocks `*-key.json`. |
| A backend route for CSV | Browser builds the file (`csv.js`) | "so no backend route is needed" (`csv.js`). |
| Filtering on the server | Filtering in the browser | Commit `1b7f75e` says "filtered in the browser". Why: "simple to explain; fine for demo-sized data" (from build plan); the backend already sends every run, so filtering is instant and needs no new endpoint or cloud calls; with thousands of runs the filters would move to `PipelineJob.list(filter=..., order_by=...)` with paging (from qa-prep.md). |
| Loading an uploaded pickle to check it (`pickle.load` / `joblib.load`) (4a) | Reading its opcodes with `pickletools` (standard library), never loading it | Decision D1 in Part 4a: "The server never unpickles uploads; Vertex AI loads the model in its own serving container" (`model_files.py`); loading a pickle runs code from the file. |
| Building Method 2 images with Custom Prediction Routines or a local `docker build` (4b) | Cloud Build, as its own service account `mlops-build-sa` | Decisions D1–D2 in Part 4b: those need a Docker daemon, docker login and a large push from the portal machine and don't work on Cloud Run; a build runs `pip install` on user requirements, so it gets least privilege |
| Importing or running `predictor.py` to check it (4b) | Parsing it with `ast` | Decision D3 in Part 4b: "predictor.py is only parsed with ast, never imported or run: it runs later inside the serving container on Vertex AI, not on this server" (`custom_model_files.py`) |
| The SDK's `Model.deploy` / `Endpoint.deploy` (Part 5) | `EndpointServiceClient.deploy_model`, which returns at once, and the browser polls the operation every 15 s | Decision D8 in Part 5: "The SDK's deploy() waits the whole 10-20 minutes; this client returns at once and the browser polls" (`vertex_deploy.py`) |
| The training prices in `pricing:` for endpoints (Part 5) | A separate `prediction_pricing` block (online prediction list prices) | Decision D1 in Part 5: endpoints are billed at prediction prices, per replica in 30-second steps while deployed, which differ from training prices |
| The request-response BigQuery table for active predictions (Part 6) | Cloud Monitoring's `prediction_count` metric, last 60 minutes | Decision D2 in Part 6: the metric exists for every endpoint and is free to read; the table exists only when logging is on and every read is a query |
| `aiplatform.Endpoint(endpoint_name=…)` to read one endpoint (Part 6) | `EndpointServiceClient.get_endpoint` + `MessageToDict` | Part 6 Problems: the SDK object loads lazily, so a wrong ID didn't raise `NotFound` (a 500 instead of a 404) |
| A Cloud Logging query per filter change (3b) | One Cloud Logging call per run (newest 500), filters in the browser | Decision D2 in Part 3b, same idea as 1b: "the backend sends the run's entries once, so filters cost no extra Cloud Logging calls" (`LogViewer.jsx`); a load takes ~4–5 s, so instant filters matter. |

---

## 2. Connections map (frontend ↔ backend ↔ cloud)

```
                         ┌──────────────────────────────────────────────┐
   Browser               │ React app (http://localhost:5173)            │
                         │ App.jsx → sections/*.jsx → api.js → fetch()  │
                         └───────────────┬──────────────────────────────┘
                                         │ GET /api/...   (same origin)
                         ┌───────────────▼──────────────────────────────┐
   Vite dev server       │ vite.config.js proxy: /api → localhost:8000  │
                         └───────────────┬──────────────────────────────┘
                                         │
                         ┌───────────────▼──────────────────────────────┐
   FastAPI (uvicorn)     │ main.py  ── /api/health                      │
   port 8000             │  ├─ pipelines.py ─ /api/pipelines            │
                         │  │                 /api/pipelines/{job_id}  │
                         │  ├─ run_sync.py ── /api/pipeline-runs (GET), │
                         │  │   /api/pipeline-runs/refresh (POST),      │
                         │  │   /api/cost-per-pipeline   (Part 9)       │
                         │  │   └─ run_store.py ◄► runs.db (SQLite,     │
                         │  │      git-ignored; ":memory:" in mock mode)│
                         │  ├─ costs.py ───── /api/costs/{job_id}       │
                         │  │   │             /api/cost-trends          │
                         │  │   └─ billing.py (maths + BigQuery query)  │
                         │  ├─ logs.py ────── /api/logs/{job_id}        │
                         │  ├─ models.py ──── /api/models (GET, POST)   │
                         │  │   ├─ model_files.py (file check, stdlib)  │
                         │  │   └─ model_metadata.py (metadata rules)   │
                         │  ├─ custom_models.py ─ /api/models/custom    │
                         │  │   ├─ custom_model_files.py (ast, pins)    │
                         │  │   ├─ custom_image.py (recipe, Cloud Build)│
                         │  │   └─ models.py (shared registration code) │
                         │  ├─ deployments.py ─ /api/deployments        │
                         │  │                   /api/deployments/options│
                         │  │   /api/deployments/operations/{e}/{o}     │
                         │  │   ├─ deployment_rules.py (cost, split)    │
                         │  │   ├─ deployment_rows.py (endpoint → rows) │
                         │  │   └─ vertex_deploy.py (all Vertex calls)  │
                         │  ├─ endpoints.py ── /api/endpoints/{e} (GET, │
                         │  │   DELETE), /api/endpoints/{e}/deployed-   │
                         │  │   models/{m} (DELETE)  (Part 6)           │
                         │  │   └─ deployment_rules/_rows, vertex_deploy│
                         │  └─ config.py ◄── config.yaml (git-ignored)  │
                         │                ◄── mock_data.json (mock mode)│
                         └──────┬───────────────┬───────────────┬───────┘
                     ADC        │ aiplatform    │ bigquery      │ logging SDK
                                ▼               ▼               ▼
                    Vertex AI Pipelines   BigQuery billing   Cloud Logging
                    (PipelineJob,         export             (list_entries:
                     CustomJob)           <BILLING_TABLE>     newest 500, 1 page)

                    models.py (4a), ADC:
                      storage ──► gs://<BUCKET>/registered-models/<model>/<version>/
                                    artifacts/model.pkl|model.joblib  (if_generation_match=0)
                                    metadata.json
                      aiplatform ──► Vertex AI Model Registry (Model.upload with parent_model
                                     for new versions; Model.list for the table)

                    custom_models.py (4b), ADC:
                      storage ──► gs://<BUCKET>/registered-models/<model>/<version>/
                                    artifacts/<file>, source/predictor.py, source/requirements.txt,
                                    source/build-context.tar.gz (only when built), metadata.json
                      cloudbuild ──► Cloud Build (regional, runs as mlops-build-sa)
                                       reads build-context.tar.gz from the bucket
                                       docker build, then pushes ──► Artifact Registry mlops-repo
                                       <REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/<model>:<version>
                                       build log ──► Cloud Logging
                                     get_build every 10 s until the build finishes
                      aiplatform ──► Vertex AI Model Registry (custom container: image,
                                     /predict, /health, port 8080; Vertex pulls the image at deploy)

                    deployments.py → vertex_deploy.py (Part 5), ADC:
                      aiplatform ──► Vertex AI Model Registry (Model.list + ModelRegistry.list_versions
                                     for the form; Model("<model>@<version>") checks the version)
                      aiplatform ──► Vertex AI endpoints (Endpoint.list → to_dict() for the dashboard;
                                     Endpoint.list(filter=display_name) to find one; Endpoint.create
                                     with request-response logging → bq://<PROJECT_ID>.endpoint_logs)
                      aiplatform_v1 EndpointServiceClient (<REGION>-aiplatform.googleapis.com)
                                 ──► deploy_model (returns at once), get_operation (browser polls every 15 s)
                      Vertex AI service agent ──► BigQuery endpoint_logs.request_response_logging
                                     (written by Vertex, not the portal; table created and 1 row seen on 3 Nov)

                    endpoints.py → vertex_deploy.py (Part 6), ADC:
                      aiplatform_v1 EndpointServiceClient ──► get_endpoint (details; NotFound → 404),
                                     undeploy_model with the new traffic split (returns at once; the browser
                                     polls the same operation route), delete_endpoint (waits ≤ 120 s)
                      monitoring_v3 MetricServiceClient ──► Cloud Monitoring list_time_series
                                     prediction_count of one endpoint, last 60 min (free; failure → "Not available")

   Browser ── "View logs" / "Open run logs" / "Open in Cloud Logging" link (new tab)
             ──► Cloud Logging Console (the URL is built by pipelines.py logging_url())

   Laptop terminal (Rohit runs these, not Claude Code):
     pipelines/sample_pipeline.py [--name <name>] ── aiplatform SDK (ADC) ──► Vertex AI Pipelines
         (Part 9a: Job ID <name>-<time>, compiled pipelines/<name>.json, label pipeline=<name minus -pipeline>)
         pipeline_root gs://<BUCKET>/pipeline-root, runs as mlops-pipeline-sa
         save_model step ──► gs://<BUCKET>/models/sample-model/model.pkl
     setup.sh <PROJECT_ID> ── gcloud ──► APIs, bucket, Artifact Registry, service account, IAM roles

   Inside each pipeline step (on Vertex AI, as mlops-pipeline-sa), Part 3a:
     step code ── mlops_logger (copied in by KFP) ── JSON line on stdout ──► Cloud Logging
         resource.type "ml_job", resource.labels.job_id = the step's custom job; JSON → jsonPayload
     mlops_logger ── HTTP ──► metadata server (service account; machine type: nothing on Vertex)
```

| From → To | How | Auth used | config.yaml key | File where it lives | Mock mode |
|---|---|---|---|---|---|
| Browser → Vite dev server | `fetch('/api/...')` in `getJson()`; the model upload with `postForm()` (`POST`, `FormData` body, multipart); the deploy form with `postJson()` (`POST`, JSON body, Part 5); undeploy and delete with `deleteJson()` (`DELETE`, `confirm_name` in the query, Part 6) | none (local) | none | `frontend/src/api.js` | same |
| Vite → FastAPI | Dev proxy `'/api': 'http://localhost:8000'` | none (local) | none | `frontend/vite.config.js` | same |
| Browser → FastAPI (container, Part 7) | No Vite: FastAPI serves the built `frontend/dist` with `StaticFiles(html=True)` mounted at `/` **after** every `/api` route, on port 8080; `fetch('/api/...')` is same-origin | none (local) | none | `backend/main.py` (mount only if `frontend/dist` exists), `Dockerfile` | same |
| config.yaml → every backend file | `load_config()` runs once at import, from `CONFIG_PATH` (repo-root `config.yaml`, or the `MLOPS_CONFIG` env var when set, Part 7: only for Cloud Run; in the container `/app/config.yaml` is a read-only mount); others do `from config import settings` | none | all keys | `backend/config.py` | `use_mock_data: true` switches the routes below to mock data |
| mock_data.json → routes | `load_mock_data(section)` reads one section: `pipelines`, `pipeline_details`, `billing_rows`, `logs`, `models`, `deployments`, `model_versions`, `prediction_counts` (Part 6) | none | `use_mock_data` | `backend/config.py`, called from `pipelines.py`, `costs.py`, `logs.py`, `models.py`, `custom_models.py`, `deployments.py`, `endpoints.py`, `run_sync.py` (Part 9) | this *is* mock mode |
| FastAPI → Vertex AI (list runs) | Since Part 9 only on Refresh: `aiplatform.PipelineJob.list(filter='create_time>="<newest stored>"', order_by="create_time desc")` (no filter when the database is empty; `>=` since `78cce68`, so the newest stored run comes back and is skipped by the stored-ID check), then `PipelineJob.get` + `CustomJob.get` per step for each new and each unfinished run; every call goes through `note_vertex_call` (counted, printed). Until Part 9, `list_pipelines()` called `PipelineJob.list()` on every load | ADC of whoever runs uvicorn | `project_id`, `region` (`aiplatform.init`) | `backend/run_sync.py` `new_job_ids()`, `fetch_and_save()`; `pipelines.py` `fetch_pipeline_job()` | Refresh returns zeros, no Google call |
| FastAPI → local run database (Part 9) | `sqlite3.connect(runs_database_path())`, one table `runs`; every value a `?` / `:name` parameter; page load, paging, filters, the run pickers (`/api/pipelines`), finished-run details and `/api/cost-per-pipeline` read only this | none (local file) | `runs_database` (default `runs.db`, relative to the repo root) | `backend/run_store.py`, called from `run_sync.py` and `pipelines.py`; path from `config.py` `runs_database_path()` | `:memory:` database filled from `mock_data.json` per request (`pipelines` + `pipeline_details`, with estimates); the file is never touched; `/api/pipelines` and details still return `mock_data.json` directly |
| FastAPI → Vertex AI (one run) | Since Part 9 only for a run that is unfinished or not stored (a finished stored run's details come from `runs.db`): `aiplatform.PipelineJob.get(job_id)` then `aiplatform.CustomJob.get(...)` per step for the machine type; each step's `depends_on` comes from the same job's `pipelineSpec.root.dag.tasks.<task>.dependentTasks` (Part 1d, no extra call) | ADC | `project_id`, `region` | `pipelines.py` `get_pipeline_details()`, `machine_type_of()` | returns `pipeline_details[job_id]`, or 404 |
| FastAPI → pricing table | `settings["pricing"]` passed into `estimate_run_cost()`; since Part 5 `settings["prediction_pricing"]` passed into `check_deploy_form`, `endpoint_to_rows` and `deployment_cost` | none | `pricing`, `prediction_pricing` | `backend/costs.py`; `backend/deployments.py` → `deployment_rules.py` / `deployment_rows.py` | same pricing, mock tasks / mock endpoints |
| FastAPI → Vertex AI endpoints (Part 5) | `Model.list` + `ModelRegistry(model).list_versions()` (form options); `Model(model_name="<model>@<version>")` (`NotFound` → 400); `Endpoint.list(order_by=…)` → `to_dict()` (dashboard); `Endpoint.list(filter='display_name="…"')`; `Endpoint.create(…, enable_request_response_logging, sampling 1.0, bq://<PROJECT_ID>.<endpoint_logs_dataset>, sync=True)`; `aiplatform_v1.EndpointServiceClient(api_endpoint=<REGION>-aiplatform.googleapis.com).deploy_model(endpoint, deployed_model, traffic_split)` without waiting, `get_operation(request={"name": …})`; every call gets the project and region | ADC of whoever runs uvicorn (Vertex AI User); the deployed model runs as `mlops-pipeline-sa` (or Vertex's default when the field is empty) | `project_id`, `region`, `pipeline_service_account` (form default), `endpoint_logs_dataset`, `prediction_pricing` | `backend/vertex_deploy.py`, called from `backend/deployments.py` | options from `model_versions`, dashboard from `deployments` (Vertex-shaped endpoints through the same `endpoint_to_rows`); POST checks everything and returns `mock-new-endpoint` / `mock-operation`; the poll answers done at once; no Google call |
| FastAPI → Vertex AI endpoints + Cloud Monitoring (Part 6) | `EndpointServiceClient(api_endpoint=<REGION>-aiplatform.googleapis.com)`: `get_endpoint(name=…)` → `MessageToDict`, `undeploy_model(endpoint, deployed_model_id, traffic_split)` without waiting, `delete_endpoint(name=…).result(timeout=120)`; `monitoring_v3.MetricServiceClient().list_time_series(name=projects/<PROJECT_ID>, filter=prediction_count AND endpoint_id, interval = last 60 min, view FULL)`; the endpoint is always re-read before an undeploy or delete | ADC of whoever runs uvicorn (Vertex AI User; Monitoring read, checked with a direct `timeSeries` read) | `project_id`, `region`, `prediction_pricing` | `backend/vertex_deploy.py`, called from `backend/endpoints.py` | endpoints from `deployments`, counts from `prediction_counts`; undeploy returns `mock-operation`, delete returns `deleted: true`; nothing changes; no Google call |
| Vertex AI endpoint → BigQuery (Part 5) | Request-response logging set on the endpoint at creation; Vertex creates the table `request_response_logging` in the dataset and writes sampled requests and responses | the Vertex AI service agent (`roles/aiplatform.serviceAgent` on the project) | `endpoint_logs_dataset` | set in `vertex_deploy.create_endpoint` | not used. Real rows (3 Nov, Part 5 piece 7): Vertex created the table (partitioned by hour on `logging_time`) and wrote 1 row for the first prediction, about 5–18 min later |
| FastAPI → BigQuery billing export | `bigquery.Client(project=...)`, parameterised query (run ID, dates and `project_id`: only the portal's own project is counted, `8ef47f5`), `_PARTITIONTIME` window, `maximum_bytes_billed=100_000_000` | ADC | `project_id`, `billing_table` | `backend/billing.py` `query_billing_rows()`, called from `costs.py` `load_billing_rows()` / `load_all_billing_rows()` | rows from `billing_rows` (no date window); no BigQuery call |
| FastAPI → Cloud Logging (read a run's logs, 3b) | `cloud_logging.Client(project=...)` created inside the function, then `client.list_entries(filter_=..., order_by=DESCENDING, max_results=500, page_size=500)`; each entry → `to_api_repr()` (same JSON as `gcloud logging read --format=json`) | ADC of whoever runs uvicorn; needs log read rights (Logs Viewer) | `project_id` | `backend/logs.py` `read_log_entries()`, called from `load_raw_entries()` / `get_run_logs()` | entries from `mock_data.json` → `logs[job_id]` (stored newest first like the API); no Cloud Logging call |
| FastAPI → Cloud Storage (model file + metadata, 4a) | `storage.Client(project=...)` created inside the function; `blob.upload_from_string(data, if_generation_match=0)` for `…/artifacts/model.pkl` (or `.joblib`), then `metadata.json`; `blob.delete()` only to undo the upload when Vertex fails | ADC of whoever runs uvicorn; needs write rights on the bucket | `project_id`, `bucket` | `backend/models.py` `upload_model_file()`, `write_metadata()`, `model_blob()` | no Cloud Storage call: mock registration checks everything and writes nothing; the Artifact Location still shows `config.yaml`'s bucket |
| FastAPI → Vertex AI Model Registry (4a) | `aiplatform.Model(model_name=...)` (does the model exist? `NotFound` → no), `aiplatform.Model.upload(..., parent_model=..., is_default_version=True, sync=True)`, `aiplatform.Model.list(order_by="create_time desc")`; every call passes `project=` and `location=` | ADC (Vertex AI User) | `project_id`, `region` (also picks the `us` / `europe` / `asia` prebuilt image registry) | `backend/models.py` `find_parent_model()`, `register_in_vertex()` (since 4b also called by `custom_models.py`, with the custom container's `/predict`, `/health` and port 8080), `list_models()` | list from `mock_data.json` → `models`; POST returns 409 for a mock version that exists, else steps "SKIPPED (mock mode)" and a fake `vertex_model`; the mock list doesn't change |
| FastAPI → Cloud Storage (Method 2 files, 4b) | `models.version_folder_used` (list the version folder, max 1 result), then `upload_one` per file with `if_generation_match=0`: artifact, `predictor.py`, `requirements.txt`, and `build-context.tar.gz` when the portal builds; `delete_blobs` removes this request's files if a later step fails; `metadata.json` via `models.write_metadata` | ADC of whoever runs uvicorn; bucket write rights | `project_id`, `bucket` | `backend/custom_models.py` `upload_step`, `upload_sources`, `delete_blobs` | no Cloud Storage call; mock registration checks everything and writes nothing |
| FastAPI → Cloud Build (4b) | `cloudbuild_v1.CloudBuildClient()` created inside the function; `create_build(parent=projects/<PROJECT_ID>/locations/<REGION>, build=…)` with the GCS build context, one `docker build` step, `images=[…]` (push), `service_account=…mlops-build-sa…`, `CLOUD_LOGGING_ONLY`, 20-min timeout; then `get_build` on `…/builds/<BUILD_ID>` every 10 s (not `operation.result()`, D8) | ADC of whoever runs uvicorn (needs to create builds); the build itself runs as `mlops-build-sa` | `project_id`, `region`, `bucket`, `build_service_account`, `artifact_repo` (image name) | `backend/custom_image.py` `build_image`, `wait_for_build`, called from `custom_models.py` | no build: step "SKIPPED (mock mode)" |
| Cloud Build → Cloud Storage / Artifact Registry / Cloud Logging (4b) | Reads `build-context.tar.gz`, pushes `<REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/<model>:<version>`, writes the build log | `mlops-build-sa`: `storage.objectViewer` on the bucket, `artifactregistry.writer` on `mlops-repo`, `logging.logWriter` on the project | – | `setup.sh` section 6 grants the roles | not used |
| UI → Cloud Logging | Plain link, opens Console in a new tab; filter + time range in the URL | the user's own browser login to the Console | `project_id` (in `?project=`) | URL built in `pipelines.py` `logging_url()`; shown in `PipelineDetails.jsx` (run + each step) and `LogViewer.jsx` (the viewer's filter, time range run creation → now) | details links point to a fake `demo-project`; the Log Viewer link is built live by `get_run_logs`, so it carries `config.yaml`'s `project_id` |
| Pipeline script → Vertex AI + GCS | `aiplatform.PipelineJob(...).submit(service_account=...)`; outputs under `pipeline_root` | ADC on the laptop to submit; the run itself runs as `mlops-pipeline-sa` | `project_id`, `region`, `bucket`, `pipeline_service_account` | `pipelines/sample_pipeline.py` `submit_pipeline()` | not used (always real; costs money) |
| Pipeline step → Cloud Logging | `print(json.dumps(entry))` in `write_log`; Vertex sends the step's stdout to Cloud Logging (`ml_job`, job_id = the step's custom job); `severity` becomes the entry level | the step's service account `mlops-pipeline-sa` (`logging.logWriter`) | `project_id` (passed as a pipeline parameter since `747bb0a`) | `sdk/mlops_logger.py`; inputs from `logging_inputs()` in `pipelines/sample_pipeline.py` | not used (tests capture stdout instead) |
| Pipeline step → metadata server | `urllib.request` GET `http://metadata.google.internal/computeMetadata/v1/...` with `Metadata-Flavor: Google`, 1 s timeout, None on any error | none (local to the machine) | none | `sdk/mlops_logger.py` `read_metadata_server()` | tests replace it with a fake dict |
| setup.sh → gcloud / IAM / APIs | `gcloud services enable`, `gcloud storage buckets create`, `gcloud artifacts repositories create`, `gcloud iam service-accounts create`, `add-iam-policy-binding` | the active gcloud profile (owner-level rights needed) | none: project ID is the first argument | `setup.sh` | not used |

---

## 3. File map

One row per file in `git ls-files` (except `frontend/package-lock.json`): 109 files (Part 9 added
`run_store.py`, `run_sync.py`, `test_run_store.py`, `test_run_sync.py`, `PipelineTable.jsx`, `CostPerPipeline.jsx`
and `docs/COST_PROOF.md`; Part 7 added
`Dockerfile`, `.dockerignore`, `.gitlab-ci.yml`, `DEPLOYMENT.md` and `test_mock_mode.py`, and
`README.md` now has its row; Part 1d added `PipelineGraph.jsx` and `test_pipeline_graph.py`; Part 1e added `test_pipelines.py`).
"Created in" is the commit that added the file; later commits that changed it are in
brackets.

| File | What it does | Why it was created (why a separate file) | Created in | Imports / calls | Is used by |
|---|---|---|---|---|---|
| `.gitignore` | Keeps secrets, venv, node_modules, build output, model files and editor files out of Git | Repo-wide ignore list; `config.yaml` is listed first because it holds real values | `0a17f36` (`81b87e9`, `e403a64` added `sdk/build/` and `*.egg-info/`, `747dd48` `config.mock.yaml`, `794f17e` `*.db`) | none | Git |
| `README.md` | Project README: use case, six modules, architecture, mock quick start, real setup, usage per module, SDK, tests and CI, sample config files, layout, costs | PRD deliverable "5. README with setup and usage guide"; replaced GitLab's starter text (0g) | `bcaebd3` (merged in `2761454`; replaced in `fa169e1`, `35d664b`) | links to `DEPLOYMENT.md`, `config.example.yaml`, `examples/custom_model/` | readers of the repo |
| `DEPLOYMENT.md` | Infrastructure (setup.sh table, owner role bindings, user roles), configuration keys, ADC, local run, container, Cloud Run (documented only), CI, costs | PRD deliverables "3. Infrastructure/configuration documentation" and "4. Deployment instructions"; kept out of the README so the README stays a guide | `993a231` (`7cba84d`, `fa169e1`) | none | readers of the repo, `README.md` |
| `Dockerfile` | Two stages: `node:22-slim` builds the React app, `python:3.11-slim` runs uvicorn on 8080 as non-root UID 1000 with `frontend/dist` and (since `0c7a203`) `serving/` copied in | One container serves app + API (Part 7 D2); config and credentials are mounted at run time, never in the image | `747dd48` (`0c7a203`) | `backend/requirements.txt`, `frontend/package*.json`, `serving/` | `docker build` (Rohit, 4 Nov) |
| `.dockerignore` | Keeps `config.yaml`, `config.*.yaml`, `.env`, `*-key.json`, `.git`, venv, node_modules, old builds and unused folders out of the build context (`serving/` is not ignored: Method 2 builds read `serving/server.py`, `0c7a203`) | Secrets never reach the image; no blanket `*.json` rule because `mock_data.json` and `package*.json` are needed | `747dd48` (`0c7a203`) | none | `docker build` |
| `.gitlab-ci.yml` | Two jobs: `frontend` (npm ci, lint, build) and `backend-tests` (pip install, mock `config.yaml` from the example, `pytest backend sdk -q`), `needs: []` | CI in mock mode with no credentials (Part 7 D3); the sed / grep lines are quoted because of `: ` | `88c0e7a` | none | GitLab shared runners (pipeline #6535 passed); same commands can run locally |
| `CLAUDE.md` | Project rules: coding rules, stack, GCP rules, workflow | Rules the AI pair programmer reads at the start of each session (reason for the file name: Claude Code reads `CLAUDE.md` automatically) | `0a17f36` (`8321aee`, `eafa0df`, `9a655e3`, `3c2b7fa`, `81b87e9`, `ea65c94`, `b97503c`; `ad31cad` added the company-ADC line, `1e83d07` "costs" in the shared-helpers rule) | none | Claude Code sessions, Rohit |
| `docs/DEV_NOTES.md` | These development notes | Replaces the commit-by-commit walkthrough; updated after every part (rule in `CLAUDE.md`) | `ea65c94` (`b97503c`, `daec022`, `c50fa68`, `4881f94`, `82f1f9e`, `3f99361`, `2bf0467`, `4a: dev notes`, `4b: dev notes`, `5: dev notes`, `6: dev notes`, `7: dev notes`, `8a: dev notes`, `9: dev notes`) | none | Rohit, for study and the demo |
| `docs/COST_PROOF.md` | Where every estimate price lives (config key, file:line, use in `costs.py`), the formula, Mumbai list prices from Google's Vertex AI pricing page (13 Nov, screenshots in `docs/price-proof/`), one real run worked by hand | Part 9d: Rakesh asked for proof of the prices; prices are filled in by Rohit, not looked up or invented | `37bbfbc` | none | Rohit, the panel |
| `H_Sai_Rohit.md` | The problem statement (PRD) | Kept in the repo so it can be followed "strictly" (`CLAUDE.md`) | `0a17f36` | none | `CLAUDE.md` points to it |
| `config.example.yaml` | Safe template of all settings, with placeholder values and the pricing table | Committed copy; real values go in git-ignored `config.yaml` (its header comment) | `0a17f36` (`5faf9b1`, `59872e7`, `3375973`, `794f17e` `runs_database`) | none | Copied to `config.yaml`; `test_costs.py` copies its pricing block. `59872e7` added `build_service_account` ("Cloud Build runs as this account when the portal builds a Method 2 model image"); `3375973` added `prediction_pricing` (online prediction prices, asia-south1, checked 3 Nov 2026; copied by `test_deployment_rules.py`) and `endpoint_logs_dataset` |
| `setup.sh` | One-time GCP setup: APIs, bucket, Artifact Registry, service account, IAM roles | Infrastructure as a re-runnable script ("Safe to run again: it skips anything that already exists") | `0a17f36` (`8321aee`, `c316eb3`, `59872e7` added section 6: `mlops-build-sa` with `storage.objectViewer` on the bucket, `artifactregistry.writer` on `mlops-repo`, `logging.logWriter` on the project) | `gcloud` | Rohit, by hand |
| `backend/config.py` | Loads `config.yaml` into `settings`; `load_mock_data()`; optional `MLOPS_CONFIG` path (Part 7); `runs_database_path()` (Part 9) | One place for settings; mock loader "lives here, next to the settings, because every module (2-6) will reuse it" | `8245e94` (`bb4e62a`, `7cba84d`) | `yaml`, `json`, `os`, `pathlib` | `main.py`, `pipelines.py`, `costs.py`, `logs.py`, `models.py`, `custom_models.py`, `deployments.py`, `endpoints.py`, `test_costs_api.py`, `test_logs_api.py`, `test_models_api.py`, `test_custom_models_api.py`, `test_deployments_api.py`, `test_endpoints_api.py`, `test_mock_mode.py` |
| `backend/main.py` | Creates the FastAPI app, includes routers, `/api/health`, hides the FutureWarning; serves the built `frontend/dist` at `/` when it exists (Part 7) | App entry point; module routers are added here | `8245e94` (`bb4e62a`, `6782bf3`, `21faff2`, `4442488`, `b69cff8`, `ad31cad`, `3863e6a`, `6390423`, `794f17e` added `run_sync.router`) | `config`, `pipelines`, `costs`, `logs`, `models`, `custom_models`, `deployments`, `endpoints`, `fastapi`, `fastapi.staticfiles`, `pathlib` | uvicorn (`main:app`), `test_costs_api.py`, `test_logs_api.py`, `test_models_api.py`, `test_custom_models_api.py`, `test_deployments_api.py`, `test_endpoints_api.py`, `test_mock_mode.py` |
| `backend/requirements.txt` | Backend Python packages | One install list for the backend venv; 4a added `python-multipart` ("lets FastAPI read file uploads and form fields (Module 4)"), 4b `google-cloud-build` ("Cloud Build: builds Method 2 model images (Module 4)"), Part 6 `google-cloud-monitoring>=2.22` ("Cloud Monitoring: prediction counts per deployed model (Module 6)") | `8245e94` (`6782bf3`, `4442488`, `59872e7`, `3863e6a`) | none | `uv pip install -r` |
| `backend/pipelines.py` | Module 1 routes: list runs, one run's details; job → dict mapping; Cloud Logging URLs; `task_dependencies` for the execution graph (Part 1d); a missing or badly written Job ID → 404 (8a); since Part 9 `list_pipelines` reads `runs.db`, finished-run details come from `runs.db`, and every Vertex call goes through `note_vertex_call` / `fetch_pipeline_job` | "One PRD module = one backend file" (`CLAUDE.md`) | `bb4e62a` (`2a77b69`, `6782bf3`, `cad4326`, `cdda664`, `e6e2c45`) | `config`, `aiplatform`, `fastapi` | `main.py`, `costs.py` (calls `get_pipeline_details`), `logs.py` (`get_pipeline_details`, `logging_url`, `short_status`) (`models.py` used `last_part` until `59872e7`) |
| `backend/run_store.py` | Local SQLite run database (Part 9b/9c): `open_store`, `save_run`, `where_clause`, `row_to_run`, `list_runs`, `count_runs`, `get_unfinished_job_ids`, `newest_create_time`, `cost_per_pipeline`, `get_details`; `FINISHED_STATUSES` | Rakesh: "don't call the GCP API on every refresh"; plain SQL with the standard library, no settings or Google imports, so tests and mock mode pass their own connection | `794f17e` (`16bb666`) | `sqlite3`, `json` | `run_sync.py`, `pipelines.py`, `costs.py` (`FINISHED_STATUSES`), `test_run_store.py`, `test_run_sync.py` |
| `backend/run_sync.py` | Routes `GET /api/pipeline-runs` (page + total), `POST /api/pipeline-runs/refresh` (new + unfinished runs only, returns `vertex_calls`), `GET /api/cost-per-pipeline`; `open_runs_db` (file, or `:memory:` from mock data), `save_with_cost` | Keeps `pipelines.py` (already over 200 lines) from growing; one place for "when is Vertex AI called" | `794f17e` (`16bb666`) | `config`, `costs`, `pipelines`, `run_store`, `aiplatform`, `fastapi` | `main.py`, `test_run_sync.py` |
| `backend/mock_data.json` | Sample runs, run details, billing rows, (since 3b) Cloud Logging entries and (since 4a) registered models for mock mode | Data, not code; read by `load_mock_data()`. 3b added `logs` (15 / 5 / 3 entries for the FAILED / SUCCEEDED / RUNNING mock runs, newest first) and `_logs_note`: "Shapes copied from a real run's Cloud Logging entries (31 Oct); all IDs, project, hostnames and times are fake." 4a added `models` (`iris-classifier` v1, `churn-xgb` v2, shaped like `GET /api/models`) and `_models_note`; 4b added a third model `lgbm-iris` v1 (custom image, older create time so newest-first order stays); Part 5 added `_deployments_note` ("Vertex-shaped endpoints as endpoint.to_dict() gives them; they go through endpoint_to_rows like real ones. All IDs are fake."), `deployments` (the IRIS, CHURN and OLD endpoints of `test_deployment_rows.py`) and `model_versions` (`iris-classifier` 1–2, `churn-xgb` 1–2, `lgbm-iris` 1); Part 6 added `_prediction_counts_note` (made-up counts) and `prediction_counts` (`{"2001": 14, "3001": 120, "3002": 0}`); Part 1d added `depends_on` to every task in `pipeline_details` | `bb4e62a` (`2a77b69`, `6782bf3`, `cad4326`, `21faff2`, `4442488`, `b69cff8`, `ad31cad`, `3863e6a`, `cdda664`) | none | `config.load_mock_data()` |
| `backend/costs.py` | Module 2: estimate maths (Approach 2), compare (no % error when the actual cost is 0, 8a), the two cost routes | Module 2's backend file; estimate functions take `pricing` as an argument "so the tests can use fixed agreed prices" | `5faf9b1` (`6782bf3`, `abeb3d8`, `cad4326`, `f6e1a3d`, `1cf1701`, `787b626`, `794f17e` imports `FINISHED_STATUSES` from `run_store`) | `billing`, `config`, `pipelines`, `fastapi` | `main.py`, `test_costs.py`, `test_costs_api.py`, `deployment_rules.py` (`compute_cost_per_hour`, `accelerator_cost_per_hour`, since `3375973`) |
| `backend/billing.py` | Module 2 Approach 1: SKU categories, INR→USD per row, per-task allocation, trends, partition windows, the BigQuery query (limited to the portal's `project.id`, 8a) | Kept apart from `costs.py` so "the plain functions ... do the maths, so pytest can check them without Google" (docstring). Agreed exception to "one module = one backend file": the PRD splits Module 2 into two independent approaches, so `costs.py` = Approach 2 + routes and `billing.py` = Approach 1; "one file per approach" is easier to explain than an extra glue file (from build plan) | `656718a` (`cad4326`, `8ef47f5`) | `google.cloud.bigquery`, `datetime` | `costs.py`, `test_billing.py` |
| `backend/logs.py` | Module 3 Log Viewer: run filter, API filter, task names by custom job, readable messages for Vertex events, entry → row, the Cloud Logging read, `GET /api/logs/{job_id}` | "One PRD module = one backend file" (`CLAUDE.md`); docstring "Module 3: Logging Viewer - recent Cloud Logging entries of one pipeline run." Pure functions first (`d0b35d9`), route later | `d0b35d9` (`21faff2`, `ff2c2da`) | `json`, `config`, `pipelines`, `google.cloud.logging`, `fastapi` | `main.py`, `test_logs.py`, `test_logs_api.py` |
| `backend/model_files.py` | Module 4: checks an uploaded `.pkl` / `.joblib` without loading it: extension, size, pickle header, every class it would import (`pickletools`), unsafe imports, framework classes; `read_capped` (8a) reads an upload with a size cap | Docstring: "The server never unpickles uploads; Vertex AI loads the model in its own serving container." Standard library only, so the security check is tested on its own (D1, D7) | `afb450f` (`83f9f23`) | `pickletools` | `models.py`, `test_model_files.py` |
| `backend/model_metadata.py` | Module 4 metadata rules: name / version / label / tag rules, prebuilt serving container per framework, GCS paths, version description, form check, metadata record; since `59872e7` also `model_to_dict` (a Vertex model's dict → list row) | "Pure functions, no Google Cloud calls (the routes and Google calls are in models.py)"; agreed exception to one backend file per module (D7) | `fdaf314` (`59872e7`) | `re` | `models.py`, `custom_models.py`, `test_model_metadata.py` |
| `backend/models.py` | Module 4 Method 1: `POST /api/models` (check → GCS upload without overwrite → `Model.upload` → `metadata.json`), `GET /api/models`, mock mode; since `59872e7` also the code Method 2 shares: `metadata_form` (the 11 form fields via `Depends`), `version_folder_used`, custom container routes in `register_in_vertex`, `registration_method` | Routes and the Cloud Storage / Vertex AI calls only; "The file check is in model_files.py, the metadata rules in model_metadata.py" (docstring) | `4442488` (`59872e7`, `83f9f23`) | `config`, `model_files`, `model_metadata`, `google.cloud.aiplatform`, `google.cloud.storage`, `fastapi` | `main.py`, `custom_models.py`, `test_models_api.py` |
| `backend/custom_model_files.py` | Module 4 Method 2 checks: `predictor.py` parsed with `ast` (top-level `load` / `predict`), `requirements.txt` exact pins, framework pin, artifact name and size (pickles: 4a's scan), Artifact Registry image URI | Docstring: "predictor.py is only parsed with ast, never imported or run"; checks kept apart like `model_files.py` (Part 4b D3, D6) | `b417330` | `ast`, `re`, `model_files` | `custom_models.py`, `test_custom_model_files.py` |
| `backend/custom_image.py` | Module 4 Method 2 image: Python version, Dockerfile, build context (`.tar.gz`), image name, GCS paths, and the Cloud Build call (`build_image`, `wait_for_build`) | Docstring: "everything about the model image … and the Cloud Build call that builds and pushes it"; no `settings` import, values come as arguments (Part 4b D1, D6, D8) | `9a1cc44` (`b1f66fb` moved `build_image` in, `7807fd4` polling) | `io`, `tarfile`, `time`, `google.cloud.devtools.cloudbuild_v1`, reads `serving/server.py` | `custom_models.py`, `test_custom_image.py`, `test_custom_image_build.py` |
| `backend/custom_models.py` | Module 4 Method 2 route `POST /api/models/custom`: checks, GCS uploads, Cloud Build (or own image), Vertex registration, `metadata.json`, mock mode, six steps | Docstring: "custom predictor route, Cloud Storage uploads, Cloud Build and Vertex AI. Checks are in custom_model_files.py, the image recipe in custom_image.py, shared registration code in models.py." | `b69cff8` (`b1f66fb`, `83f9f23`) | `config`, `custom_image`, `custom_model_files`, `model_files`, `model_metadata`, `models`, `fastapi` | `main.py`, `test_custom_models_api.py` |
| `backend/deployment_rules.py` | Module 5 pure rules: `deployment_cost` (hourly / daily / monthly / accelerator / so far), `traffic_split_after_deploy` (Vertex SDK's rule, key `"0"`), `check_deploy_form` with `check_replicas` / `check_accelerator`; Part 6 `traffic_split_after_undeploy` | Docstring: "pure rules (cost maths, traffic split, deploy form checks). No Google calls." Pricing and region passed in "like costs.py"; "The dashboard rows and the cost per endpoint live in deployment_rows.py" (Part 5 D9) | `3375973` (`dffd5fd`, `8035744` moved the rows out, `8b40b0c`) | `re`, `costs` (`compute_cost_per_hour`, `accelerator_cost_per_hour`) | `deployment_rows.py`, `deployments.py`, `endpoints.py`, `test_deployment_rules.py`, `test_deployment_checks.py` |
| `backend/deployment_rows.py` | `seconds_since`, `endpoint_to_rows` (one Vertex endpoint → one row per deployed model or one "NO MODEL DEPLOYED" row), `endpoint_costs` (cost per endpoint); Part 6 `predictions_by_model` (Monitoring series → count per deployed model) | Docstring: "one Vertex endpoint (endpoint.to_dict()) -> dashboard rows, and the cost per endpoint. Pure, no Google calls." Split out of `deployment_rules.py` at 293 lines (~200-line rule) | `8035744` (code written in `dffd5fd`; `8b40b0c`) | `datetime`, `deployment_rules` (`deployment_cost`) | `deployments.py`, `endpoints.py`, `test_deployment_rows.py` |
| `backend/deployments.py` | Module 5 routes: `GET /api/deployments/options`, `GET /api/deployments`, `POST /api/deployments` (`DeployRequest`), `GET /api/deployments/operations/{endpoint_id}/{operation_id}`; mock mode; each step's 400 / 502 message | Docstring: "routes, mock mode and the error message of each step. The rules are in deployment_rules.py, the dashboard rows in deployment_rows.py, and the Vertex AI calls in vertex_deploy.py" | `ad31cad` | `re`, `datetime`, `fastapi`, `pydantic`, `config`, `deployment_rows`, `deployment_rules`, `vertex_deploy` | `main.py`, `test_deployments_api.py` |
| `backend/vertex_deploy.py` | Every Vertex AI call of Module 5: `model_versions`, `endpoint_dicts`, `model_version_exists`, `endpoints_called`, `create_endpoint`, `build_deployed_model`, `start_deploy` (`deploy_model` without waiting), `operation_status`, `endpoint_client`; Module 6 (Part 6): `endpoint_dict` (`get_endpoint`), `prediction_series` (Cloud Monitoring), `start_undeploy`, `delete_endpoint` | Docstring (since `3863e6a`): "Modules 5 and 6: the Vertex AI and Cloud Monitoring calls … deployments.py / endpoints.py turn them into the step's 400 / 404 / 502 message"; split out so `deployments.py` stays near 200 lines (`ad31cad` commit body) | `ad31cad` (`3863e6a`, `3ea4e3d`) | `datetime`, `google.cloud.aiplatform`, `aiplatform_v1`, `monitoring_v3`, `google.protobuf.json_format`, `google.api_core.exceptions.NotFound` | `deployments.py`, `endpoints.py` |
| `backend/endpoints.py` | Module 6 routes: `GET /api/endpoints/{endpoint_id}`, `DELETE /api/endpoints/{endpoint_id}/deployed-models/{deployed_model_id}`, `DELETE /api/endpoints/{endpoint_id}` (both with `confirm_name`); `check_id`, `load_endpoint`, `load_prediction_counts`, `endpoint_details`, `check_confirmation`, `find_deployed_model`, `check_endpoint_empty`; mock mode | Docstring: "routes, mock mode and safety checks. The rules are in deployment_rules.py, the rows in deployment_rows.py, and the Vertex AI / Cloud Monitoring calls in vertex_deploy.py. The endpoint list itself is GET /api/deployments (shared with Module 5)." (Part 6 D4–D6) | `3863e6a` (`3ea4e3d`, `80378de`) | `re`, `sys`, `datetime`, `fastapi`, `google.api_core.exceptions` (`FailedPrecondition`, `NotFound`), `config`, `deployment_rows`, `deployment_rules`, `vertex_deploy` | `main.py`, `test_endpoints_api.py` |
| `backend/conftest.py` | Puts `backend/` on the import path (by being there); since Part 9 an autouse fixture `temporary_runs_database` points `settings["runs_database"]` at a temp file | "Its presence makes pytest put backend/ on the import path"; the fixture keeps every test away from the real `runs.db` | `5faf9b1` (`794f17e`) | `pytest`, `config` | pytest |
| `backend/tests/test_costs.py` | 11 unit tests for the estimate maths and `compare_costs` | Hand-checked expected values, agreed 29 Oct | `5faf9b1` (`1cf1701`) | `costs` | pytest |
| `backend/tests/test_costs_api.py` | 14 mock-mode API tests for `/api/costs/{job_id}`, `/api/cost-trends`, `/api/pipelines/{job_id}` | API tests with `TestClient`, no Google calls (workflow rule in `CLAUDE.md` / 0e) | `6782bf3` (`abeb3d8`, `cad4326`, `f6e1a3d`, `1cf1701`) | `main.app`, `costs`, `config.settings` | pytest |
| `backend/tests/test_billing.py` | 12 unit tests for `billing.py` | Hand-checked values; round rate 88 INR/USD so sums are easy | `656718a` | `billing` | pytest |
| `backend/tests/test_logs.py` | 12 unit tests L1–L12 for the pure functions in `logs.py` | "No Google Cloud calls. Expected values agreed in the 3b chat on 1 Nov, shapes copied from a real run." | `d0b35d9` (`21faff2` appended the API tests, `0b1a97e` moved them out again) | `logs` | pytest |
| `backend/tests/test_logs_api.py` | 7 mock-mode API tests A1–A7 for `/api/logs/{job_id}` | Split out of `test_logs.py` when it reached 234 lines (~200-line rule), "same split as test_costs / test_costs_api" | `0b1a97e` | `main.app`, `logs`, `config.settings` | pytest |
| `backend/tests/test_model_files.py` | 10 unit tests MF1–MF10 for `model_files.py` on tiny hand-made pickles | "Expected values agreed in the 4a chat on 1 Nov; no Google Cloud calls, nothing is unpickled" | `afb450f` (`b75b83f` INST assert) | `model_files`, `pickle` (only `dumps`, to build inputs) | pytest |
| `backend/tests/test_custom_model_files.py` | 10 unit tests CF1–CF10 for `custom_model_files.py` | "Expected values agreed in the 4b chat on 2 Nov; nothing is imported, run or unpickled" | `b417330` | `custom_model_files` | pytest |
| `backend/tests/test_custom_image.py` | 5 unit tests CI1–CI5 for the image recipe | "Expected values agreed in the 4b chat on 2 Nov; nothing is built or uploaded" | `9a1cc44` | `custom_image`, `tarfile` | pytest |
| `backend/tests/test_custom_image_build.py` | 3 tests CB1–CB3 for `build_image` with a fake Cloud Build client | "no Google calls"; added with the polling fix | `7807fd4` | `custom_image`, `cloudbuild_v1` (only the status values) | pytest |
| `backend/tests/test_model_metadata.py` | 12 unit tests MM1–MM12 for `model_metadata.py` | "Expected values agreed in the 4a chat on 1 Nov; no Google Cloud calls" | `fdaf314` | `model_metadata` | pytest |
| `backend/tests/test_models_api.py` | 8 mock-mode API tests MA1–MA8 for `/api/models` (multipart upload) | API tests in their own file from the start (same split as `test_logs_api.py`) | `4442488` (`59872e7` `registration_method` assert, `b69cff8` third mock model) | `main.app`, `models`, `config.settings` | pytest |
| `backend/tests/test_custom_models_api.py` | 9 mock-mode API tests CA1–CA9 for `/api/models/custom`, using the real sample files | Same pattern as `test_models_api.py` | `b69cff8` | `main.app`, `custom_models`, `config.settings`, `examples/custom_model/*` | pytest |
| `backend/tests/test_deployment_rules.py` | 13 unit tests P1–P6 (deployment cost) and T1–T7 (traffic split); Part 6 added U1–U9 (split after undeploy); `TEST_PREDICTION_PRICING`, `close` | "Expected values worked out by hand and agreed on 3 Nov"; a copy of the `prediction_pricing` block "so the tests check the maths against the agreed numbers even if someone edits config.yaml" | `3375973` (`8b40b0c`) | `deployment_rules`, `pytest` | pytest; `test_deployment_checks.py`, `test_deployment_rows.py` and `test_endpoints_api.py` import its `TEST_PREDICTION_PRICING` (and `close`) |
| `backend/tests/test_deployment_checks.py` | 14 unit tests V1–V14 for `check_deploy_form` | "Expected messages agreed on 3 Nov"; split by topic so no test file passes ~200 lines | `dffd5fd` | `deployment_rules`, `test_deployment_rules` (prices) | pytest |
| `backend/tests/test_deployment_rows.py` | 6 unit tests R1–R5 + `seconds_since` on the IRIS, CHURN and OLD endpoint dicts; Part 6 added P1 (predictions) | Expected values "worked out by hand and agreed on 3 Nov"; its own file from `dffd5fd` on, split by topic so no test file passes ~200 lines; import changed to `deployment_rows` in `8035744` | `dffd5fd` (`8035744`, `8b40b0c`) | `deployment_rows`, `test_deployment_rules` (prices, `close`) | pytest |
| `backend/tests/test_deployments_api.py` | 10 mock-mode API tests A1–A10 (deploy) for the four `/api/deployments` routes | Same pattern as `test_costs_api.py` (autouse `mock_mode` fixture); "Expected values were worked out by hand from mock_data.json and agreed on 3 Nov" | `ad31cad` | `main.app`, `config.settings` | pytest |
| `backend/tests/test_endpoints_api.py` | 14 mock-mode API tests E1–E13 and the no-counts unit test of `endpoint_details` | Same pattern as `test_deployments_api.py` (autouse `mock_mode` fixture); "Expected values were worked out by hand from mock_data.json and agreed on 3 Nov" | `3863e6a` (`3ea4e3d`) | `main.app`, `config` (`settings`, `load_mock_data`), `endpoints` (`endpoint_details`), `test_deployment_rules` (prices) | pytest |
| `backend/tests/test_pipeline_graph.py` | 3 tests G1–G3: `task_dependencies` on a hand-built dict and on a dict without `pipelineSpec`, and the mock details route returning `depends_on` | Part 1d's tests in their own small file, so `test_costs_api.py` (where the old details-route tests live) doesn't grow | `cdda664` | `main.app`, `config.settings`, `pipelines.task_dependencies` | pytest |
| `backend/tests/test_pipelines.py` | 10 tests P1–P10 (pipelines): `last_part`, `short_status`, `duration_seconds`, `work_out_trigger_type`, `job_to_dict` (full and not-started run), `task_to_dict` (step that never ran, step that ran with its log link), `oldest_first`, `machine_type_of` (found / deleted job) | Module 1's real-mode mapping had no unit tests (it was built before 0e); a `FakeJob` with `to_dict()` stands in for Vertex AI, so no Google calls | `6bc951f` | `pipelines` (the module, to monkeypatch `machine_type_of` and `aiplatform.CustomJob.get`), `config.settings`, `google.api_core.exceptions.NotFound` | pytest |
| `backend/tests/test_run_store.py` | 7 tests RS1–RS7: save / read back, replace, survives closing, pagination, filters, unfinished IDs, cost per pipeline | Part 9 asked for store tests with a temporary file and no GCP calls | `794f17e` (`16bb666`) | `run_store`, `pytest` | pytest; `make_run` reused by `test_run_sync.py` |
| `backend/tests/test_run_sync.py` | 10 tests SY1–SY10: first Refresh, finished not re-fetched / unfinished updated, same-second run not skipped (SY9), zero Vertex calls on pages, 422 page size, 502, mock mode, stored estimate, mock cost per pipeline, COST_PROOF run against its hand-worked value (SY10) | Proves Refresh's rules and the zero-call claim with a `FakeVertex` | `794f17e` (`16bb666`, `78cce68`, `b258bf8`) | `main.app`, `run_sync`, `run_store`, `pipelines`, `costs`, `config`, `test_costs` (`TEST_PRICING`, `close`, `step`) | pytest |
| `backend/tests/test_mock_mode.py` | One test: 10 read routes answer 200 in mock mode while `google.auth.default` raises `DefaultCredentialsError` | Proves mock mode needs no Google credentials (Part 7 D5), for CI and the container's mock run | `6390423` | `google.auth`, `main.app`, `config.settings` | pytest, `.gitlab-ci.yml` |
| `frontend/.gitignore` | Ignores node_modules, dist, logs inside `frontend/` | Part of the Vite React template the frontend was created from; 0b removed the template's extras (from build plan) | `be5656f` | none | Git |
| `frontend/.oxlintrc.json` | oxlint rules (React hooks rules, `only-export-components`) | Lint settings for `npm run lint` | `be5656f` | none | oxlint |
| `frontend/index.html` | The one HTML page; loads `/src/main.jsx` | Vite's entry page (single-page app) | `be5656f` | `main.jsx` | browser, Vite |
| `frontend/package.json` | npm packages and scripts (`dev`, `build`, `lint`) | Frontend dependency list | `be5656f` (`423196c` added recharts) | none | npm |
| `frontend/vite.config.js` | React plugin + `/api` proxy to port 8000 | Proxy avoids CORS | `be5656f` | `@vitejs/plugin-react` | Vite |
| `frontend/src/main.jsx` | Mounts `<App />` with `CssBaseline` in `StrictMode` | React entry point | `be5656f` | `App.jsx`, MUI | `index.html` |
| `frontend/src/App.jsx` | Top bar (project + region from `/api/health`, and a MOCK DATA chip when `use_mock_data` is true, 8a), side menu, swaps sections | The single page; menu and main area built from one `SECTIONS` list | `be5656f` (`9d6a886`, `059c1b5`) | `api.js` (`getHealth`), all 6 section files, MUI | `main.jsx` |
| `frontend/src/api.js` | Every backend call: `readJson` (shared error handling), `getJson`, `postForm`, `postJson` (5), `getHealth`, `getPipelines`, `getPipelineRuns` and `refreshPipelineRuns` (9b), `getCostPerPipeline` (9c), `getPipelineDetails`, `getRunCost`, `getCostTrends`, `getRunLogs`, `getModels`, `registerModel`, `registerCustomModel` (4b), `getDeployments`, `getDeploymentOptions`, `startDeployment`, `getDeploymentStatus` (5), `deleteJson`, `getEndpointDetails`, `undeployModel`, `deleteEndpoint` (6) | "All calls to the backend live in this file"; 4a moved the error handling into `readJson` so the multipart `postForm` shares it (`getJson` behaves the same); `postJson` sends a JSON body through the same `readJson` | `be5656f` (`9d6a886`, `0e5ea06`, `abeb3d8`, `423196c`, `b201000`, `f8b989a`, `8389536`, `2fa55d9`, `2ddc371`, `d947774`, `a43239f`) | `fetch`, `FormData`, `JSON.stringify`, `URLSearchParams` | `App.jsx`, `PipelineDashboard.jsx`, `PipelineDetails.jsx`, `CostAnalysis.jsx`, `LogViewer.jsx`, `ModelRegistry.jsx`, `ModelDeployment.jsx`, `EndpointManagement.jsx`, `EndpointDetails.jsx` |
| `frontend/src/format.js` | `formatTime`, `formatDuration`, `formatLabels`, `formatCost` (since `1e83d07`), `orDash` and `machineText` (moved from `DeploymentTable.jsx` in `d947774`), `formatSplit` (`a43239f`) | Shared display helpers "for reuse across sections" (`eafa0df`, `CLAUDE.md` rule); `formatCost` moved here from `CostAnalysis.jsx` when Model Deployment became its second user ("Shared by Cost Analysis and Model Deployment") | `eafa0df` (`1e83d07`, `d947774`, `a43239f`) | `Intl.NumberFormat` | `PipelineDashboard.jsx`, `PipelineDetails.jsx`, `CostBreakdown.jsx`, `ActualCostCards.jsx`, `CostTrends.jsx`, `LogTable.jsx`, `LogPayloadDialog.jsx`, `RegistrationStatus.jsx`, `ModelTable.jsx`, `DeploymentForm.jsx`, `DeployProgress.jsx`, `DeploymentTable.jsx`, `DeploymentCostTable.jsx`, `EndpointTable.jsx`, `EndpointDetails.jsx`, `EndpointModelsTable.jsx`, `ConfirmDialog.jsx`, `EndpointActionStatus.jsx` |
| `frontend/src/csv.js` | `toCsv`, `downloadCsv` (browser download) | "shared by the per-step cost table and the daily cost trend" | `423196c` | `Blob`, `URL` | `CostBreakdown.jsx`, `CostTrends.jsx` |
| `frontend/src/sections/PipelineDashboard.jsx` | Module 1 section: filter, page and page-size state; loads one page from `/api/pipeline-runs` (no Vertex call); Refresh calls `/api/pipeline-runs/refresh` and shows what it did; opens details. Since Part 9 filtering and sorting are done in SQL, and the table is in `PipelineTable.jsx` | Module 1's one section file | `be5656f` placeholder (`9d6a886`, `eafa0df`, `d5fb78a`, `1b7f75e`, `9a655e3`, `93c2f1b`, `cf4a4b0`, `0e5ea06`, `0f8c259`, `794f17e`) | `api.js` (`getPipelineRuns`, `refreshPipelineRuns`), `PipelineTable`, `PipelineToolbar`, `PipelineDetails` | `App.jsx` |
| `frontend/src/sections/PipelineToolbar.jsx` | Search box, status filter, date filters, sort toggle, Refresh button | Display-only part moved out when the section grew (`9a655e3`, `CLAUDE.md` ~200-line rule) | `9a655e3` (`93c2f1b`, `cf4a4b0`) | MUI | `PipelineDashboard.jsx` |
| `frontend/src/sections/PipelineTable.jsx` | Display-only: the 14-column table (`COLUMNS`) and MUI `TablePagination` ("11–20 of 35", rows per page 5 / 10 / 25 / 50) | Moved out of `PipelineDashboard.jsx` in 9b (`CLAUDE.md` ~200-line rule) | `794f17e` | MUI, `format.js`, `StatusChip` | `PipelineDashboard.jsx` |
| `frontend/src/sections/StatusChip.jsx` | Coloured chip for a status (`DEPLOYED` green since `2fa55d9`; any other status grey) | "Shared by the runs table, the pipeline details dialog, the deployment table and the endpoint table" | `0e5ea06` (`2fa55d9`, `d947774` comment) | MUI `Chip` | `PipelineDashboard.jsx`, `PipelineDetails.jsx`, `PipelineGraph.jsx` (1d), `DeploymentTable.jsx`, `EndpointTable.jsx` |
| `frontend/src/sections/PipelineDetails.jsx` | Details dialog for one run: logs button, parameters table, execution graph (1d), tasks table | "Loads its own run's details, so the dashboard only has to remember which run is open" (`CLAUDE.md` exception added in `3c2b7fa`) | `0f8c259` (`3c2b7fa`, `327313f`) | `api.js` (`getPipelineDetails`), `format.js`, `StatusChip`, `PipelineGraph` | `PipelineDashboard.jsx` |
| `frontend/src/sections/PipelineGraph.jsx` | Execution graph for one run: `taskLevels` gives each task a column (one right of its latest dependency), columns joined by `→`, each task a box with its name, "after: a, b" for 2+ dependencies and its `StatusChip`; 71 lines | Display-only child of `PipelineDetails.jsx` (no fetching, no state), per the ~200-line / display-only file rule; no graph library | `327313f` | MUI `Box`, `Paper`, `Typography`, `StatusChip` | `PipelineDetails.jsx` |
| `frontend/src/sections/CostAnalysis.jsx` | Module 2 section: loads runs, cost, trends and (Part 9c) the estimated cost per pipeline; uses the shared `RunPicker` | Module 2's one section file | `be5656f` placeholder (`abeb3d8`, `1cf1701`, `423196c`, `b201000` moved its local `RunPicker` out, `1e83d07` moved `formatCost` to `format.js` and dropped the `formatCost` props) (`16bb666`) | `api.js`, `CostBreakdown`, `CostPerPipeline`, `CostTrends`, `RunPicker` | `App.jsx` |
| `frontend/src/sections/RunPicker.jsx` | The "Pipeline run" dropdown (`<job_id> (<status>)` items), disabled while the selected run's data loads | "Shared by Cost Analysis and the Log Viewer, so it lives in its own display-only file" (`CLAUDE.md` shared-component rule); moved unchanged out of `CostAnalysis.jsx` | `b201000` | MUI | `CostAnalysis.jsx`, `LogViewer.jsx` |
| `frontend/src/sections/CostBreakdown.jsx` | Estimated cost cards, per-step table (estimated + allocated actual), CSV export | Display-only part of Module 2 ("No fetching or state") | `abeb3d8` (`1cf1701`, `423196c`, `1e83d07`) | `csv.js`, `format.js` (`formatCost`, `formatDuration`), `ActualCostCards`, `SummaryCard` | `CostAnalysis.jsx` |
| `frontend/src/sections/ActualCostCards.jsx` | Exact-cost cards (Approach 1), difference, % error | Display-only; split out in `1cf1701` under the child-component rule: when a section passes ~200 lines, a display-only part moves into its own file in `sections/` (from build plan). With it split out, `CostBreakdown.jsx` is 151 lines and `ActualCostCards.jsx` 97 | `1cf1701` (`1e83d07`) | `format.js` (`formatCost`, `formatTime`), `SummaryCard` | `CostBreakdown.jsx` |
| `frontend/src/sections/SummaryCard.jsx` | `SummaryCard` and `CardRow` | "Shared by CostBreakdown and ActualCostCards" | `1cf1701` | MUI | `CostBreakdown.jsx`, `ActualCostCards.jsx` |
| `frontend/src/sections/CostTrends.jsx` | Daily / monthly bar charts, cost per pipeline table, daily CSV export | Display-only; "CostAnalysis loads the trends once and passes them in" | `423196c` (`1e83d07`) | `recharts`, `csv.js`, `format.js` (`formatCost`), MUI | `CostAnalysis.jsx` |
| `frontend/src/sections/CostPerPipeline.jsx` | Display-only: "Estimated cost per pipeline" table (pipeline, runs, total, average per run) and a warning when runs have no stored estimate | Part 9c; works without a billing export, unlike the trends table | `16bb666` | MUI, `format.js` (`formatCost`) | `CostAnalysis.jsx` |
| `frontend/src/sections/LogViewer.jsx` | Module 3 section: loads runs and one run's logs, filter state, `filterEntries`, `severityRank`, `uniqueTaskNames`, which entry's dialog is open | One section per PRD module, created up front in 0b as a placeholder; data, fetching and logic stay here | `be5656f` placeholder (`573082b`, `b25bdfb`, `21061c7`) | `api.js` (`getPipelines`, `getRunLogs`), `RunPicker`, `LogToolbar`, `LogTable`, `LogPayloadDialog` | `App.jsx` |
| `frontend/src/sections/LogToolbar.jsx` | Task, Minimum severity and Search messages inputs | "Display only: the filter controls above the log table. The filtering itself is in LogViewer.jsx" (same split as `PipelineToolbar.jsx`) | `b25bdfb` | MUI | `LogViewer.jsx` |
| `frontend/src/sections/LogTable.jsx` | Log table (Time, Severity chip, Task, Message), sticky header, 600 px scroll, clickable rows | "Display only: shows the log entries it is given. Loading and logic stay in LogViewer.jsx" | `573082b` (`21061c7`) | `format.js`, MUI | `LogViewer.jsx` |
| `frontend/src/sections/LogPayloadDialog.jsx` | Dialog for one log entry: structured JSON payload, stack trace as plain text, or the plain text message | "Display only: unlike PipelineDetails it loads nothing, the section passes the entry in" | `21061c7` | `format.js`, MUI | `LogViewer.jsx` |
| `frontend/src/sections/ModelRegistry.jsx` | Module 4 section: model list (load, Refresh), form state, Method 1 / Method 2 switch, file(s), container image, registration call and result, progress text | One section per PRD module; owns all state and calls, the files below are display only | `be5656f` placeholder (`f8b989a`, `8389536`) | `api.js` (`getModels`, `registerModel`, `registerCustomModel`), `ModelForm`, `RegistrationStatus`, `ModelTable`, MUI `ToggleButtonGroup` | `App.jsx` |
| `frontend/src/sections/ModelForm.jsx` | Registration form: 9 text fields from `FIELDS`, Framework (all 7 PRD frameworks) and Environment selects; Method 1: `ModelFileInput` (file picker `.pkl`, `.joblib`); Method 2: `CustomModelFiles`; Register button | "Display only: the registration form. State and the upload call stay in ModelRegistry.jsx" | `f8b989a` (`8389536`) | MUI, `CustomModelFiles` | `ModelRegistry.jsx` |
| `frontend/src/sections/CustomModelFiles.jsx` | Method 2 inputs: three file pickers (`FILE_INPUTS`: `predictor.py`, `requirements.txt`, model artifact), "Container image (optional)", the rules caption | "Display only: the Method 2 file pickers and container image field. State stays in ModelRegistry.jsx" | `8389536` | MUI | `ModelForm.jsx` |
| `frontend/src/sections/RegistrationStatus.jsx` | Progress bar + progress text, error, or success: step chips (5 or 6), joblib scan note, stored metadata table (rows a method doesn't have are left out; Method 2 rows: image source, build log link, serving routes, source location, predictor check, requirements) | "Display only: progress, error or result of a registration" (PRD workflow step 5) | `f8b989a` (`8389536`) | `format.js`, MUI | `ModelRegistry.jsx` |
| `frontend/src/sections/ModelTable.jsx` | Registered models table (11 columns, sideways scroll) | "Display only: shows the registered models it is given. Loading stays in ModelRegistry.jsx" | `f8b989a` | `format.js`, MUI | `ModelRegistry.jsx` |
| `frontend/src/sections/ModelDeployment.jsx` | Module 5 section: loads the dashboard and the form's options, form state and rules (`defaultForm`, `changedForm`), starts a deploy, polls its operation every 15 s, reloads the dashboard on start and finish; `DeploymentsContent` (spinner / error / empty / tables) | One section per PRD module; owns all state and calls, the four files below are display only (209 lines accepted, Part 5 D9) | `be5656f` placeholder (`2fa55d9`, `2ddc371`, `0224cbc`) | `api.js` (`getDeployments`, `getDeploymentOptions`, `startDeployment`, `getDeploymentStatus`), `DeploymentForm`, `DeployProgress`, `DeploymentTable`, `DeploymentCostTable`, MUI | `App.jsx` |
| `frontend/src/sections/DeploymentForm.jsx` | The deploy form: Model, Version, Endpoint Name, Region, Machine Type (with price per hour), Min / Max Replica Count, Autoscaling switch, Target CPU %, Accelerator Type / Count, Traffic Split %, Service Account, the logging checkbox, Deploy button | "Display only: the deploy form. State, form rules and the deploy call stay in ModelDeployment.jsx" | `2ddc371` (`0224cbc`) | `format.js` (`formatCost`), MUI | `ModelDeployment.jsx` |
| `frontend/src/sections/DeployProgress.jsx` | The info alert while a deploy is pending (elapsed time, traffic split, logging, progress bar), the success alert, the error alert | "Display only: the progress, success or error of a deployment. Polling stays in ModelDeployment.jsx"; moved out to keep the section near 200 lines | `2ddc371` | `format.js` (`formatDuration`), MUI | `ModelDeployment.jsx` |
| `frontend/src/sections/DeploymentTable.jsx` | The dashboard: the 9 PRD columns, one row per deployed model (or empty endpoint), sideways scroll | "Display only: shows the deployment rows it is given. Loading stays in ModelDeployment.jsx" (same pattern as `ModelTable.jsx`) | `2fa55d9` (`d947774` moved `orDash` / `machineText` to `format.js`) | `format.js` (`formatTime`, `machineText`, `orDash`), `StatusChip`, MUI | `ModelDeployment.jsx` |
| `frontend/src/sections/DeploymentCostTable.jsx` | Cost per endpoint (machine types, replicas, hourly / daily / monthly, accelerator per hour, running for, cost so far) and the pricing caption | "Display only: shows the cost per endpoint it is given. Loading stays in ModelDeployment.jsx" | `2fa55d9` | `format.js` (`formatCost`, `formatDuration`), MUI | `ModelDeployment.jsx` |
| `frontend/src/sections/EndpointManagement.jsx` | Module 6 section: loads the shared deployments list, `groupByEndpoint`, Refresh, which endpoint's dialog is open, the confirmation state, `handleConfirm` (undeploy / delete), polls an undeploy every 15 s, status alerts | One section per PRD module; owns all data and actions (206 lines accepted, Part 6 D6) | `be5656f` placeholder (`d947774`, `a43239f`) | `api.js` (`getDeployments`, `getDeploymentStatus`, `undeployModel`, `deleteEndpoint`), `EndpointTable`, `EndpointDetails`, `ConfirmDialog`, `EndpointActionStatus`, MUI | `App.jsx` |
| `frontend/src/sections/EndpointTable.jsx` | Endpoint list: Endpoint Name, ID, Region, Models ("iris-classifier v1 (100%)"), Status chip, Estimated Hourly Cost, Details button | "Display only: shows the endpoints it is given. Loading stays in EndpointManagement.jsx" | `d947774` | `format.js` (`formatCost`), `StatusChip`, MUI | `EndpointManagement.jsx` |
| `frontend/src/sections/EndpointDetails.jsx` | Details dialog for one endpoint: region, created, logging, cost, traffic split, deployed models, active-predictions captions, Delete endpoint button | "Loads its own endpoint, so the section only has to remember which endpoint is open. The Undeploy and Delete buttons only report back; EndpointManagement.jsx calls the APIs" (details-dialog exception, like `PipelineDetails.jsx`) | `d947774` (`a43239f`) | `api.js` (`getEndpointDetails`), `format.js`, `EndpointModelsTable`, MUI | `EndpointManagement.jsx` |
| `frontend/src/sections/EndpointModelsTable.jsx` | The deployed models of one endpoint (9 columns + Undeploy button) | "Display only: the deployed models of one endpoint, shown in EndpointDetails.jsx" | `d947774` (`a43239f`) | `format.js` (`formatTime`, `machineText`, `orDash`), MUI | `EndpointDetails.jsx` |
| `frontend/src/sections/ConfirmDialog.jsx` | Confirmation for undeploy / delete: safety fields table, traffic after undeploy, warning, typed endpoint name, error from the backend | "Display only, apart from the text the user types; EndpointManagement.jsx makes the API call" | `a43239f` | `format.js` (`formatSplit`), MUI | `EndpointManagement.jsx` |
| `frontend/src/sections/EndpointActionStatus.jsx` | Undeploy progress (blue, elapsed time, traffic now), success (green), error (red) | "Display only: the progress, success or error of an undeploy or delete. Polling stays in EndpointManagement.jsx" (like `DeployProgress.jsx`) | `a43239f` | `format.js` (`formatDuration`, `formatSplit`), MUI | `EndpointManagement.jsx` |
| `serving/server.py` | Prediction server copied into every built image: downloads `AIP_STORAGE_URI`, calls `predictor.load` once, answers `AIP_HEALTH_ROUTE` / `AIP_PREDICT_ROUTE` on `AIP_HTTP_PORT` (defaults `/health`, `/predict`, 8080) | Docstring: "The portal copies this file into the image next to the user's predictor.py; the portal itself never imports it." Standard library + `google-cloud-storage` (Part 4b D4) | `9a1cc44` | `http.server`, `json`, `os`, `google.cloud.storage`, the user's `predictor` | `custom_image.build_context` (copied into the image) |
| `examples/custom_model/predictor.py` | Sample predictor: `load` reads `model.txt` with `lightgbm.Booster`, `predict` returns class indexes | Sample for Method 2 and the tests (736 bytes) | `9a1cc44` | `lightgbm`, `numpy`, `os` (inside the image only) | `test_custom_models_api.py`, real registrations |
| `examples/custom_model/requirements.txt` | `lightgbm==4.6.0`, `numpy==1.26.4` | The sample's exact pins | `9a1cc44` | none | same |
| `examples/custom_model/model.txt` | LightGBM iris model in LightGBM's own text format (48,463 bytes) | Sample artifact that is not a pickle | `9a1cc44` | none | same |
| `examples/custom_model/make_model.py` | Trains the sample model and saves `model.txt` | "Fixed seed and one thread so every run gives the same model" | `9a1cc44` | `lightgbm`, `sklearn.datasets` (iris data only) | Rohit, by hand |
| `pipelines/requirements.txt` | Packages for the sample pipeline (`kfp>=2.17.3,<3`, scikit-learn 1.5.2, aiplatform, pyyaml) | "listed so this folder works on its own"; kfp raised in 3a because `embedded_artifact_path` "needs a recent kfp" | `309cbd4` (`0c15488`, `421e3a6`) | none | `uv pip install -r` |
| `pipelines/sample_pipeline.py` | 3-step KFP pipeline (load → train → save) and the script that compiles and submits it (`--fail`, `--debug`, `--name` since 9a: Job ID, compiled file, billing label and logger name per pipeline name); every step logs through the SDK | Gives the dashboard real runs, including a failed one ("so the dashboard has a failed run to show"); since 3a also the SDK's first user | `7909b05` (`0c15488`, `3a74161`, `421e3a6`, `747bb0a`, `d8d999a`) | `kfp`, `aiplatform`, `yaml`; in each step `mlops_logger` (embedded from `sdk/`) | Rohit, by hand |
| `sdk/mlops_logger.py` | Logging SDK: `initialize_logger`, `log_debug/info/warning/error`, `log_exception`; one JSON line per call on stdout | PRD Module 3 "reusable Python MLOps SDK"; its own folder so it can be packaged and embedded on its own (standard library only) | `a7ca94f` (`747bb0a` docstring) | standard library (`json`, `urllib.request`, `traceback`, ...) | each step of `sample_pipeline.py`, `test_mlops_logger.py` |
| `sdk/test_mlops_logger.py` | 16 unit tests S1–S16 | Tests next to the SDK; fake metadata server, stdout captured with `capsys` | `a7ca94f` (`747bb0a`) | `mlops_logger`, `pytest` | pytest |
| `sdk/pyproject.toml` | Packaging: `mlops-logger` 0.1.0, one module, no dependencies | "so pipeline images can 'pip install' it instead of copying mlops_logger.py around" | `e403a64` | setuptools | `pip install ./sdk`, `uv build` |

### Backend dependency tree
```
main.py
├── config.py  (settings, load_mock_data)  ◄── config.yaml, mock_data.json
├── pipelines.py ──► config.py, run_store.py, google.cloud.aiplatform
├── run_sync.py (9) ──► config.py, costs.py, pipelines.py, run_store.py, google.cloud.aiplatform
│   └── run_store.py ──► sqlite3, json   (no config or Google import)
├── costs.py
│   ├── config.py
│   ├── pipelines.py   (get_pipeline_details, reused as a plain function)
│   ├── run_store.py   (FINISHED_STATUSES, Part 9)
│   └── billing.py ──► google.cloud.bigquery   (no config import: gets values as arguments)
├── logs.py
│   ├── config.py      (settings, load_mock_data("logs"))
│   ├── pipelines.py   (get_pipeline_details, logging_url, short_status)
│   └── google.cloud.logging   (Client created inside read_log_entries only)
├── models.py
│   ├── config.py          (settings, load_mock_data("models"))
│   ├── model_files.py ──► pickletools   (standard library only; never unpickles)
│   ├── model_metadata.py ──► re         (pure rules, no config import)
│   └── google.cloud.storage, google.cloud.aiplatform   (clients created inside functions)
├── custom_models.py (4b)
│   ├── config.py          (settings, load_mock_data("models"))
│   ├── custom_model_files.py ──► ast, re, model_files.py   (never imports or runs predictor.py)
│   ├── custom_image.py ──► tarfile, cloudbuild_v1   (no config import; reads serving/server.py)
│   ├── model_metadata.py
│   └── models.py          (metadata_form, version_folder_used, model_blob, register_in_vertex, write_metadata)
├── deployments.py (5)
│   ├── config.py          (settings, load_mock_data("deployments"), load_mock_data("model_versions"))
│   ├── deployment_rules.py ──► re, costs.py (compute_cost_per_hour, accelerator_cost_per_hour)   (pure, no config import)
│   ├── deployment_rows.py ──► datetime, deployment_rules.py (deployment_cost)   (pure, no config import)
│   └── vertex_deploy.py ──► google.cloud.aiplatform, aiplatform_v1   (no config import; values as arguments)
└── endpoints.py (6)
    ├── config.py          (settings, load_mock_data("deployments"), load_mock_data("prediction_counts"))
    ├── deployment_rules.py (traffic_split_after_undeploy)
    ├── deployment_rows.py  (endpoint_to_rows, endpoint_costs, predictions_by_model)
    └── vertex_deploy.py ──► + monitoring_v3, json_format   (endpoint_dict, prediction_series, start_undeploy, delete_endpoint)

tests/test_costs.py     ──► costs.py
tests/test_run_store.py ──► run_store.py
tests/test_run_sync.py  ──► main.app, run_sync.py, run_store.py, pipelines.py, costs.py, config, test_run_store.py (make_run)
tests/test_billing.py   ──► billing.py
tests/test_costs_api.py ──► main.app, costs.py, config.settings
tests/test_logs.py      ──► logs.py
tests/test_logs_api.py  ──► main.app, logs.py, config.settings
tests/test_model_files.py    ──► model_files.py
tests/test_model_metadata.py ──► model_metadata.py
tests/test_models_api.py     ──► main.app, models.py, config.settings
tests/test_custom_model_files.py ──► custom_model_files.py
tests/test_custom_image.py       ──► custom_image.py
tests/test_custom_image_build.py ──► custom_image.py (fake CloudBuildClient, no-op sleep)
tests/test_custom_models_api.py  ──► main.app, custom_models.py, config.settings, examples/custom_model/*
tests/test_deployment_rules.py   ──► deployment_rules.py   (TEST_PREDICTION_PRICING, close)
tests/test_deployment_checks.py  ──► deployment_rules.py, test_deployment_rules.py (prices)
tests/test_deployment_rows.py    ──► deployment_rows.py, test_deployment_rules.py (prices, close)
tests/test_deployments_api.py    ──► main.app, config.settings
tests/test_endpoints_api.py      ──► main.app, config, endpoints.py (endpoint_details), test_deployment_rules.py (prices)

serving/server.py ──► predictor.py (the user's), google.cloud.storage   (runs inside the image only)
```

### SDK and pipeline dependency tree
```
pipelines/sample_pipeline.py (laptop: compile + submit, --name since 9a) ──► kfp, google.cloud.aiplatform, yaml
  └── load_data / train_model / save_model (each in its own container)
        └── mlops_logger.py (copied in by embedded_artifact_path) ──► standard library only
sdk/test_mlops_logger.py ──► mlops_logger.py   (pytest puts sdk/ on the import path)
```

### Frontend dependency tree
```
index.html → main.jsx → App.jsx ──► api.js (getHealth; readJson shared by getJson and postForm)
  ├── PipelineDashboard.jsx ──► api.js (getPipelineRuns, refreshPipelineRuns)
  │     ├── PipelineToolbar.jsx
  │     ├── PipelineTable.jsx ──► format.js, StatusChip.jsx   (9b, display only)
  │     └── PipelineDetails.jsx ──► api.js (getPipelineDetails), format.js, StatusChip.jsx
  │           └── PipelineGraph.jsx ──► StatusChip.jsx   (1d, display only)
  ├── CostAnalysis.jsx ──► api.js (getPipelines, getRunCost, getCostTrends, getCostPerPipeline)
  │     ├── CostPerPipeline.jsx ──► format.js   (9c, display only)
  │     ├── RunPicker.jsx
  │     ├── CostBreakdown.jsx ──► csv.js, format.js (formatCost since 1e83d07), SummaryCard.jsx
  │     │     └── ActualCostCards.jsx ──► format.js, SummaryCard.jsx
  │     └── CostTrends.jsx ──► recharts, csv.js, format.js
  ├── LogViewer.jsx ──► api.js (getPipelines, getRunLogs)
  │     ├── RunPicker.jsx     (shared with CostAnalysis)
  │     ├── LogToolbar.jsx
  │     ├── LogTable.jsx ──► format.js
  │     └── LogPayloadDialog.jsx ──► format.js
  ├── ModelRegistry.jsx ──► api.js (getModels, registerModel, registerCustomModel)
  │     ├── ModelForm.jsx
  │     │     └── CustomModelFiles.jsx   (Method 2 inputs, 4b)
  │     ├── RegistrationStatus.jsx ──► format.js
  │     └── ModelTable.jsx ──► format.js
  ├── ModelDeployment.jsx ──► api.js (getDeployments, getDeploymentOptions, startDeployment, getDeploymentStatus; postJson)
  │     ├── DeploymentForm.jsx ──► format.js (formatCost)
  │     ├── DeployProgress.jsx ──► format.js (formatDuration)
  │     ├── DeploymentTable.jsx ──► format.js (formatTime, machineText, orDash), StatusChip.jsx
  │     └── DeploymentCostTable.jsx ──► format.js (formatCost, formatDuration)
  └── EndpointManagement.jsx ──► api.js (getDeployments, getDeploymentStatus, undeployModel, deleteEndpoint; deleteJson)
        ├── EndpointTable.jsx ──► format.js (formatCost), StatusChip.jsx
        ├── EndpointDetails.jsx ──► api.js (getEndpointDetails), format.js (formatCost, formatSplit, formatTime)
        │     └── EndpointModelsTable.jsx ──► format.js (formatTime, machineText, orDash)
        ├── ConfirmDialog.jsx ──► format.js (formatSplit)
        └── EndpointActionStatus.jsx ──► format.js (formatDuration, formatSplit)
```

---

## 4. Part-by-part build log

General rule behind every commit (`CLAUDE.md`): "Build in small pieces; each piece must
run before the next one starts." From 0e onwards, each piece is committed only after
pytest, lint and curl checks pass. The "Why its own step" column says which piece a
commit delivered; any extra reason is quoted from the commit or code.

### Part 0a: Project setup
**Goal.** No module of its own. It prepares PRD deliverables "6. Sample configuration
files" and "3. Infrastructure/configuration documentation", and the non-functional
requirement "Authentication: Google Cloud IAM / Application Default Credentials".

**Approach we took.**
1. Wrote `.gitignore` first, with `config.yaml` at the top.
2. Added `config.example.yaml` as the safe settings template.
3. Wrote `setup.sh` to create the GCP resources.
4. Added `CLAUDE.md` (rules) and `H_Sai_Rohit.md` (PRD) to the repo.

**Why this way, not another.**
- Settings in a git-ignored `config.yaml` with a committed example, instead of values in
  code, "so real values never reach Git" (`config.example.yaml` header).
- A script instead of clicking in the Console: "Safe to run again: it skips anything
  that already exists" (`setup.sh`), so the setup can be repeated on another project.

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `0a17f36` | 0a: project setup - gitignore, setup.sh, config template | `.gitignore`, `CLAUDE.md`, `H_Sai_Rohit.md`, `config.example.yaml`, `setup.sh` | First commit: rules, PRD, ignore list, config template, setup script | Foundation before any code |

**Files created.** All five above. Every later backend file reads `config.yaml` (made
from `config.example.yaml`); the pipeline script reads it too.

**Data flow.** None yet (no running code). `setup.sh` flow: ask for confirmation →
enable APIs → create bucket → create Artifact Registry repo → create service account →
grant roles.

**Key functions.** None (shell script and config only).

**Tests & checks.** No automated tests (pytest starts in 2a). Verified by running `setup.sh` on the real projects and `git check-ignore -v config.yaml`; see [6.3 Checks per part](#63-checks-per-part), row 0a, and [6.4](#64-checks-i-ran-myself-cloud) items 1–4.

**Problems we hit & fixes.** The first `setup.sh` and `CLAUDE.md` had the trial project
ID written in them; part 0d (`8321aee`) removed it. The value is still in the history of
`0a17f36` (see Known limitations).

**Link to other parts.** 0b's `config.py` reads `config.yaml`; 0c's pipeline uses the
bucket and service account created here; 0d reworks `setup.sh`; 2a adds the pricing
block to `config.example.yaml`.

**Demo script.** Show `config.example.yaml`, then `git check-ignore -v config.yaml` to
prove the real file is ignored. No route yet.

**Be ready to answer.**
- *Why is `config.yaml` not in Git?* It holds the real project ID, bucket, service account and billing table. Only the template with placeholders is committed.
- *Can `setup.sh` be run twice?* Yes. Every resource is checked with `describe` first and skipped if it exists.
- *Why `set -e`?* "stop at the first error, so we never continue half-configured" (`setup.sh`).
- *Why a dedicated service account?* Pipelines and endpoints run as `mlops-pipeline-sa` with only the roles a step needs (least privilege), not as a person.

---

### Part 0b: Backend and frontend skeleton
**Goal.** PRD UI requirements: "a single-page dashboard ... organized into logical
sections: Pipeline Dashboard, Pipeline Cost Analysis, Logging Viewer, Model Registry,
Model Deployment, Endpoint Management. Users should be able to navigate between
sections without leaving the page." Tech stack: "Frontend: React", "Backend: Python
(FastAPI preferred)".

**Approach we took.**
1. Backend: `requirements.txt`, `config.py` (loads `config.yaml` once), `main.py` with
   `/api/health`.
2. Frontend: Vite + React project, MUI, `App.jsx` with a top bar and a side menu of 6
   sections, 6 placeholder section files, `api.js` with `getJson` and `getHealth`, and
   the `/api` proxy in `vite.config.js`.

**Why this way, not another.**
- Sections swapped with React state, not React Router (`CLAUDE.md` rule).
- Vite proxy instead of CORS in FastAPI: "the browser only talks to one server and we
  don't need CORS" (`vite.config.js`).
- `config.py` finds `config.yaml` relative to its own file "so it works no matter which
  folder the server is started from", and fails early with a helpful message if it is
  missing.

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `8245e94` | 0b: backend requirements, config loader, /api/health | `backend/config.py`, `backend/main.py`, `backend/requirements.txt` | FastAPI app that reads config and answers `/api/health` | Backend runs and can be checked with curl on its own |
| `be5656f` | 0b: frontend shell - Vite, MUI, sidebar, 6 sections, /api proxy | 15 files under `frontend/` | Page layout, menu, placeholders, proxy, `api.js` | Frontend shell that shows the health info from the backend |

**Files created or changed.** `config.py` is imported by every later backend file.
`main.py` gets one `include_router` line per module later. `api.js` gets one function
per route. `App.jsx`'s `SECTIONS` list already has all 6 modules.

**Data flow.** Page loads → `App` `useEffect` → `getHealth()` → `GET /api/health` →
Vite proxy → `health()` in `main.py` → reads `settings` →
`{"status": "ok", "project_id": "<PROJECT_ID>", "region": "asia-south1", "use_mock_data": false}`
→ top bar shows "Project: … | Region: …", or "Backend not reachable" on error.

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `load_config` | `backend/config.py` | Reads `config.yaml` with `yaml.safe_load`; clear error if missing |
| `health` | `backend/main.py` | `/api/health`: status, project, region, mock flag |
| `getJson` | `frontend/src/api.js` | `fetch` + `response.ok` check; throws an `Error` with the backend's `detail` (from 1a) |
| `getStatusText` | `frontend/src/App.jsx` | Top-bar text for loading / error / connected |
| `App`, `TopBar`, `SideMenu` | `frontend/src/App.jsx` | Layout and section switching |

**Tests & checks.** No pytest test. Covered by the `/api/health` curl in [6.2](#62-real-outputs) (200, re-run 30 Oct) and browser checks; see [6.3 Checks per part](#63-checks-per-part), row 0b.

**Problems we hit & fixes.** (none recorded in the commits)

**Link to other parts.** Every module after this adds a router to `main.py`, a function
to `api.js` and content to its placeholder section.

**Demo script.** Open `http://localhost:5173`, click through the 6 menu items (URL never
changes). `curl -s http://localhost:8000/api/health`.

**Be ready to answer.**
- *How does navigation work without a router?* `App.jsx` stores `selectedSection` in state; clicking a menu item sets it; the matching component from `SECTIONS` is rendered.
- *Why no CORS settings?* In development the browser only talks to Vite on port 5173; Vite forwards `/api` to port 8000, so it is the same origin.
- *Why check `response.ok`?* `fetch` only fails on network errors, not on HTTP 404/500, so `getJson` checks and throws itself.
- *What if `config.yaml` is missing?* `load_config` raises `FileNotFoundError` with instructions to copy the example file.

---

### Part 0c: Sample pipeline
**Goal.** Supports Module 1: "Provide a consolidated view of all Vertex AI pipeline runs
within a GCP project." The project needed real runs (succeeded and failed) to show.

**Approach we took.**
1. `pipelines/requirements.txt` (kfp 2, scikit-learn pinned to 1.5.2).
2. Three components: `load_data` (iris CSV), `train_model` (LogisticRegression → `model.pkl`),
   `save_model` (upload to GCS). First version only compiled to JSON.
3. Added submitting to Vertex AI: reads `config.yaml`, sets `pipeline_root`, labels,
   `enable_caching=False`, runs as the pipeline service account. `--fail` makes training
   fail on purpose.
4. Hid the Python 3.11 FutureWarning from `google.api_core`.

**Why this way, not another.**
- Caching off "so every run really executes instead of reusing cached results".
- `set_cpu_limit("2").set_memory_limit("4G")` "so Vertex AI picks a small, cheap machine".
- Runs as the service account "not as the user (least privilege)".
- scikit-learn pinned "so model.pkl matches the Vertex AI sklearn serving container
  later"; numpy 1.26 "so model.pkl also loads in an older numpy serving container".
- Model saved as a folder with `model.pkl` "because Vertex AI serving expects a folder
  with model.pkl".

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `309cbd4` | 0c: pipeline requirements (kfp, scikit-learn) | `pipelines/requirements.txt` | Package list | Install step before any pipeline code |
| `7909b05` | 0c: sample pipeline - load, train, save steps | `pipelines/sample_pipeline.py` | 3 components + pipeline; compile only | Pipeline compiles locally, no cloud cost |
| `0c15488` | 0c: submit sample pipeline to Vertex AI (config.yaml, service account, no caching) | `pipelines/requirements.txt`, `pipelines/sample_pipeline.py` | `load_settings`, `compile_pipeline`, `submit_pipeline`, `--fail` flag | First step that costs money, kept separate from compiling |
| `3a74161` | 0c: hide Python 3.11 FutureWarning in pipeline script | `pipelines/sample_pipeline.py` | `warnings.filterwarnings(...)` | Small fix after running it |

**Files created or changed.** Both files are new. The labels set here (`app`,
`pipeline`) show up in the dashboard (1a) and the `pipeline` label groups costs per
pipeline (2b). The `trigger` label is *not* set here, so these runs show as "Manual".

**Data flow.** `python pipelines/sample_pipeline.py [--fail]` → `compile_pipeline()`
writes `pipelines/sample_pipeline.json` (git-ignored) → `load_settings()` reads
`config.yaml` → `submit_pipeline()` → Vertex AI runs Load data → Train model → Save
model → `gs://<BUCKET>/models/sample-model/model.pkl`.

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `load_data`, `train_model`, `save_model` | `pipelines/sample_pipeline.py` | The 3 pipeline steps (each runs in its own container) |
| `sample_training_pipeline` | same | Wires the steps; sets display names and CPU/memory limits |
| `load_settings` | same | Reads `config.yaml` from the repo root |
| `compile_pipeline` | same | Compiles to `sample_pipeline.json` |
| `submit_pipeline` | same | Creates and submits the `PipelineJob` as the service account |

**Tests & checks.** No automated tests. Verified by real Vertex AI runs (succeeded and `--fail`) that Rohit submitted himself; see [6.3 Checks per part](#63-checks-per-part), row 0c, and [6.4](#64-checks-i-ran-myself-cloud) items 5–6.

**Problems we hit & fixes.**
- Google's FutureWarning about Python 3.11 support ending "in Oct 2027; harmless, hidden
  for a clean demo terminal" (`3a74161`). The same filter was later added to
  `backend/main.py` in `bb4e62a`.
- Imports must be written inside each step function, because "each step runs in its own
  container" (code comment).

**Link to other parts.** 1a/1b/1c display these runs; 1c found their machine type
(`e2-highmem-2`), which became the first row of 2a's pricing table; 2a/2b tests use
runtimes from real runs; Module 4 will register `model.pkl`.

**Demo script.** Show the 3 steps in the file, then the runs in the Pipeline Dashboard.
No portal route (submitting costs money, so not done live).

**Be ready to answer.**
- *Why disable caching?* So every run really executes and has real runtimes and costs.
- *How do you get a failed run?* `--fail` sets `fail_on_purpose=True`, and `train_model` raises a `ValueError`; Save model is then NOT_TRIGGERED.
- *Where do step outputs go?* Under `pipeline_root` = `gs://<BUCKET>/pipeline-root`.
- *Who does the run act as?* `mlops-pipeline-sa`, passed to `job.submit(service_account=...)`.

---

### Part 0d: setup.sh without IDs, and the IAM fallback
**When it happened.** `8321aee` on 27 Oct, in order (before 1a). `c316eb3` on 28 Oct,
after 1b's last commit (`cf4a4b0`) and before 1c started.

**Goal.** Deliverable "3. Infrastructure/configuration documentation"; non-functional
requirement "Authentication: Google Cloud IAM". Commit message: "no IDs in committed
files".

**Approach we took.**
1. `setup.sh` takes the project ID as its first argument instead of a value in the file;
   shows project, region and account and asks "Set up this project? (y/n)"; every gcloud
   call gets `--project`.
2. `storage.objectAdmin` moved from project level to the bucket only.
3. `CLAUDE.md` GCP section rewritten: no project ID, two gcloud profiles (`company`,
   `trial`), gcloud commands run by Rohit.
4. Later (`c316eb3`): if enabling APIs or granting project roles is not allowed, print a
   clear message and carry on instead of stopping.

**Why this way, not another.**
- Argument instead of a hard-coded ID: "The project ID is passed in, so no project ID is
  written in this file."
- Confirmation prompt "so we never set up the wrong project".
- Bucket-level storage role: "read/write files, but only in OUR bucket".
- Carry on instead of failing: "In the company project only the owner has [Project IAM
  Admin], so if it fails we print a message and carry on."

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `8321aee` | 0d: setup.sh takes project ID as argument, no IDs in committed files | `CLAUDE.md`, `setup.sh` | Argument + prompt + `--project`; bucket-only storage role; GCP rules in `CLAUDE.md` | Removing IDs from tracked files |
| `c316eb3` | 0d: setup.sh continues with a clear message when API enabling or project IAM is not allowed | `setup.sh` | `\|\| echo "..."` fallbacks on API enabling and project IAM bindings | Found when the script met the company project's permissions |

**Files created or changed.** Only `setup.sh` and `CLAUDE.md`. Header now says it
"Needs owner-level rights on the project (we used it on the trial project; in the
company project the admin created these resources instead)".

**Data flow.** `bash setup.sh <PROJECT_ID>` → no argument: usage message, exit 1 →
prompt → `n`: "Stopped. Nothing was changed." → `y`: APIs → bucket → repo → service
account → 3 project roles (message if not allowed) → bucket role.

**Key functions.** None (shell script).

**Tests & checks.** No automated tests. Verified by running `setup.sh` on the company project and checking the IAM bindings; see [6.3 Checks per part](#63-checks-per-part), row 0d, and [6.4](#64-checks-i-ran-myself-cloud) items 3–4.

**Problems we hit & fixes.** In the company project the script stopped (because of
`set -e`) when it was not allowed to enable APIs or grant project roles. Fix: `> /dev/null
2>&1 || echo "  Not allowed to grant $ROLE (needs Project IAM Admin). Ask the project owner."`
and the same for APIs ("needs Service Usage Admin").

**Link to other parts.** Makes the repo safe to push (no project ID in current files).
The security points in the cheat sheet rest on this part.

**Demo script.** `bash setup.sh` with no argument shows the usage line; then show the
roles list and the bucket-only grant in the file. Don't run it for real in the demo.

**Be ready to answer.**
- *Which roles does the service account get?* `aiplatform.user`, `logging.logWriter`, `artifactregistry.reader` on the project, and `storage.objectAdmin` on our bucket only.
- *Why not `storage.objectAdmin` on the whole project?* Least privilege: it should only touch our bucket.
- *What happens if you lack IAM rights?* The script prints which role failed and asks you to contact the project owner, then continues.
- *Why 8 APIs?* "The 7 APIs from the access request, plus the IAM API (needed to create the service account ourselves on the trial project)".

---

### Part 0e: Workflow rules
**When it happened.** `81b87e9` on 29 Oct 15:59, after 1c's last commit (`3c2b7fa`) and
before 2a's first commit (`5faf9b1`).

**Goal.** No PRD bullet. Process rules that support deliverable "7. Unit tests for core
backend functionality".

**Approach we took.** Added a "Workflow (agreed 29 Oct)" section to `CLAUDE.md`: Claude
Code runs pytest, lint and curl after every piece; uses given expected values for cost
maths; commits only after checks pass with a part prefix, files added by name; never
force-push, hard-reset, rebase or amend without asking; never runs gcloud / bq / gsutil.
Also git-ignored `.claude/settings.local.json` ("personal Claude Code permissions, not
shared").

**Why this way, not another.** Expected values come from the prompt, "don't derive them
from the code", so tests check what the code *should* do. Goal of the part: "hand routine
checks and commits to Claude Code safely, so Sai Rohit's time goes into understanding the
code" (from build plan). gcloud / bq / gsutil stay with Rohit because the snap-installed
gcloud crashes inside Claude Code's sandbox and, on purpose, for least privilege; they are
on Claude Code's deny list (from build plan).

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `81b87e9` | 0e: add workflow rules (tests, commits, terminal) to CLAUDE.md | `.gitignore`, `CLAUDE.md` | Workflow section; ignore personal settings file | Process change, not module code |

**Files created or changed.** `CLAUDE.md`, `.gitignore`.

**Data flow.** Not applicable.

**Key functions.** None.

**Tests & checks.** Nothing to test (rules only). It defines the checks used from 2a on; see [6.3 Checks per part](#63-checks-per-part), row 0e.

**Problems we hit & fixes.** (none recorded in the commit)

**Link to other parts.** Every 2a/2b commit follows these rules (tests with hand-checked
values, part prefixes).

**Demo script.** Show the Workflow section of `CLAUDE.md`.

**Be ready to answer.**
- *Did you use AI?* Yes, Claude as a pair programmer; the rules in `CLAUDE.md` limit what it may run and every commit carries a Co-Authored-By line.
- *How do you know the tests are right?* Expected values were worked out by hand and agreed before the tests were written.
- *Who runs cloud commands?* Rohit, in his own terminal; Claude Code never runs gcloud, bq or gsutil.

---

### Part 0g: Company GitLab remote
**When it happened.** 1 Nov 2026, 12:36 IST: merge `2761454` "0g: connect company GitLab (merge
starter README)". The repo was first pushed to GitHub (`origin`); the company GitLab project is the
repo that is evaluated.

**Goal.** No PRD module. The PRD's deliverables have to be in the company GitLab project.

**What was done.**
1. The GitLab project was created for Rohit with GitLab's starter `README.md` (`bcaebd3` "Initial
   commit", author Krupa HT, 30 Oct 2026). It shares no history with the local repo.
2. The GitLab project was added as a second remote named `gitlab` (`origin` stays GitHub).
3. `2761454` merged GitLab's `main` into the local `main` (the only change it brings: the 93-line
   starter `README.md`), so the local history contains GitLab's first commit and pushing `main`
   needs no force.

**Access and settings.**
- Pushing to GitLab uses a fine-grained personal access token limited to this one project, permission Repository → Code only (read/push), expires 1 Dec 2026; typed in the terminal at push time, never stored in a file (git credential cache, 1 hour, in memory).
- `main` is a protected branch in the GitLab project (no force push), which fits the `CLAUDE.md`
  rule "never run git push --force".
- CI runs on the company's shared GitLab instance runners, switched on for the project on 4 Nov
  (Part 7 D4; pipeline #6535 passed).

**Files.** `README.md` (GitLab's starter text) until Part 7's `fa169e1` replaced it with the
project README.

**Be ready to answer.**
- *Why a merge commit and not a force push?* GitLab's first commit had different history; merging
  it keeps both histories and `main` is protected, so a force push is not allowed (and is against
  the project rules).

---

### Part 1a: Pipeline list
**Changed in Part 9b.** `list_pipelines` no longer calls `PipelineJob.list` on every load; it reads the local run database, which the dashboard's Refresh fills (see Part 9). The mapping (`job_to_dict`) is unchanged.

**Goal.** PRD Module 1: "The application should display all available Vertex AI pipeline
runs. For each pipeline run, display at minimum: Pipeline Name, Pipeline Run ID, Pipeline
Job ID, Status, Creation Time, Start Time, End Time, Duration, Pipeline Template Name,
Region, Trigger Type (Manual / Scheduled / API), Labels (if available), Service Account
Used, Project ID."

**Approach we took.**
1. Backend first: `pipelines.py` with `GET /api/pipelines`, small helpers, and
   `job_to_dict`; `load_mock_data` in `config.py`; `mock_data.json` with 3 runs
   (RUNNING, FAILED, SUCCEEDED).
2. Frontend: `getPipelines()` in `api.js`; better error messages in `getJson` (uses the
   backend's `detail`); table with all 14 columns built from a `COLUMNS` list; status
   chips; spinner / error / empty states; `minWidth: 0` in `App.jsx`.

**Why this way, not another.**
- 502 instead of a bare 500 when Vertex AI fails: "so the frontend can show it, e.g. when
  the gcloud login has expired".
- Project ID from settings, because "The resource name holds the project NUMBER, not the ID".
- Run ID from the `vertex-ai-pipelines-run-billing-id` label, falling back to the Job ID.
- One `COLUMNS` list: "Header and cells are both built from this list", so they can't
  get out of step.

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `bb4e62a` | 1a: GET /api/pipelines - list Vertex AI pipeline runs with all PRD fields, mock mode | `backend/config.py`, `backend/main.py`, `backend/mock_data.json`, `backend/pipelines.py` | Route, mapping helpers, mock data, router included, FutureWarning hidden in `main.py` | Backend route checkable with curl |
| `9d6a886` | 1a: pipeline table - all PRD columns, status chips, loading/error/empty states | `frontend/src/App.jsx`, `frontend/src/api.js`, `frontend/src/sections/PipelineDashboard.jsx` | Table UI, `getPipelines`, `detail` in errors, `minWidth: 0` | UI on top of the working route |

**Files created or changed.** New: `pipelines.py`, `mock_data.json`. Changed: `config.py`
(mock loader), `main.py` (router), `App.jsx`, `api.js`, `PipelineDashboard.jsx`.

**Data flow.** Section opens → `useEffect` → `loadRuns()` → `getPipelines()` →
`GET /api/pipelines` → `list_pipelines()` → mock: `load_mock_data("pipelines")`;
real: `aiplatform.PipelineJob.list(order_by="create_time desc")` → `job_to_dict()` per
job → JSON list → `setRuns` → table. One item:
```json
{"pipeline_name": "demo-training-pipeline", "run_id": "1111111111111111111",
 "job_id": "demo-training-pipeline-20261020143000", "status": "SUCCEEDED",
 "create_time": "...Z", "start_time": "...Z", "end_time": "...Z", "duration_seconds": 430,
 "template_name": "demo-training-pipeline", "region": "...", "trigger_type": "Manual",
 "labels": {"app": "mlops-portal", "pipeline": "demo-training", "...": "..."},
 "service_account": "demo-pipeline-sa@demo-project.iam.gserviceaccount.com",
 "project_id": "demo-project"}
```

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `list_pipelines` | `backend/pipelines.py` | `/api/pipelines`: mock or Vertex AI list, 502 on error |
| `job_to_dict` | same | One `PipelineJob` → the 14 PRD fields |
| `last_part` | same | Text after the last `/` (Job ID from a resource name) |
| `short_status` | same | `PIPELINE_STATE_SUCCEEDED` → `SUCCEEDED` |
| `duration_seconds` | same | Seconds between two ISO times; until now if still running |
| `work_out_trigger_type` | same | `scheduleName` → Scheduled; label `trigger: api` → API; else Manual |
| `load_mock_data` | `backend/config.py` | Reads one section of `mock_data.json` |
| `PipelineTable`, `PipelineContent` | `PipelineDashboard.jsx` | Table; spinner / error / empty / table |

**Tests & checks.** No pytest test for `job_to_dict` or `/api/pipelines` (see [6.5 Test gaps](#65-test-gaps)). Covered by the `/api/pipelines` curl in [6.2](#62-real-outputs) (3 mock runs, re-run 30 Oct), curl on real runs and browser checks; see [6.3 Checks per part](#63-checks-per-part), row 1a.

**Problems we hit & fixes.**
- The whole page scrolled sideways with the wide table. Fix: `minWidth: 0` on the main
  box, "so only a wide table scrolls sideways, not the whole page".
- Errors showed only "failed with status 502". Fix: `getJson` now shows FastAPI's
  `detail` text.

**Link to other parts.** 1b filters and sorts this list; 1c opens details by `job_id`;
2a/2b use `getPipelines()` for the run picker and `run_id` to find billing rows.

**Demo script.** Open Pipeline Dashboard, point at the 14 columns and coloured chips.
`curl -s http://localhost:8000/api/pipelines`.

**Be ready to answer.**
- *How do you know the trigger type?* Vertex AI only records schedules (`scheduleName`). API runs are marked by our own `trigger: api` label; everything else is Manual.
- *Run ID vs Job ID?* Job ID is the last part of the resource name; Run ID is the numeric billing ID Vertex AI puts in a label (also used to join billing rows in 2b).
- *Why 502?* It means "problem talking to Google", which is different from a bug in our code (500) or a wrong ID (404).
- *Why is Project ID taken from config?* The resource name contains the project number, not the ID.

---

### Part 1b: Search, filters, sort, refresh
**Changed in Part 9b.** `filterRuns` / `sortRuns` were removed: search, status, dates and sort are now SQL in `run_store.where_clause` / `list_runs`, because with paging the browser holds only one page. Refresh now asks Vertex AI only for new and unfinished runs. The toolbar is unchanged (see Part 9).

**Goal.** PRD Module 1 Additional Features: "Search by pipeline name, Filter by status,
Filter by creation date, Refresh button, Sort by latest execution."

**Approach we took.**
1. Moved display helpers into `format.js` (and a `CLAUDE.md` rule for it).
2. Refresh button: `loadRuns` for the first load, `handleRefresh` for the button.
3. Search box and status filter, filtered in the browser (`filterRuns`).
4. Moved the controls into `PipelineToolbar.jsx` (and a `CLAUDE.md` rule for
   display-only child files).
5. Date filter (from / to, local time, both days included).
6. Newest / oldest sort toggle by creation time (`sortRuns`).

**Why this way, not another.**
- Filtered list "Worked out on every render from the current state, so it never gets out
  of date" (no second copy in state).
- Sort by creation time, "because a pending or queued run has no start time yet". (The
  PRD says "latest execution"; creation time was used for that reason.)
- Dates read in local time: "a bare '2026-10-27' would be read as UTC".
- Toolbar shown in every state "so Refresh can retry after an error".

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `eafa0df` | 1b: move display helpers to format.js for reuse across sections | `CLAUDE.md`, `frontend/src/format.js`, `PipelineDashboard.jsx` | `formatTime`, `formatDuration`, `formatLabels` moved; rule added | Refactor only, "for reuse across sections" |
| `d5fb78a` | 1b: refresh button (loadRuns for first load, handleRefresh for the button) | `PipelineDashboard.jsx` | Refresh button | One PRD bullet |
| `1b7f75e` | 1b: search by pipeline name and status filter (filtered in the browser) | `PipelineDashboard.jsx` | `filterRuns`, search and status state | Two PRD bullets |
| `9a655e3` | 1b: move toolbar into PipelineToolbar.jsx (display-only child component) | `CLAUDE.md`, `PipelineDashboard.jsx`, `PipelineToolbar.jsx` | Controls moved; ~200-line rule added | Refactor only, before adding more controls |
| `93c2f1b` | 1b: filter by creation date (from/to, local time, both days included) | `PipelineDashboard.jsx`, `PipelineToolbar.jsx` | Two date fields; date logic in `filterRuns` | One PRD bullet |
| `cf4a4b0` | 1b: newest/oldest sort toggle by creation time | `PipelineDashboard.jsx`, `PipelineToolbar.jsx` | `sortRuns`, toggle button | One PRD bullet |

**Files created or changed.** New: `format.js`, `PipelineToolbar.jsx`. Changed:
`PipelineDashboard.jsx`, `CLAUDE.md` (two rules).

**Data flow.** No new backend call. Typing / choosing → `setSearchText`, `setStatus`,
`setFromDate`, `setToDate`, `setNewestFirst` → re-render →
`sortRuns(filterRuns(runs, ...), newestFirst)` → table shows "Showing X of Y runs".
Refresh → `handleRefresh()` → spinner → `loadRuns()` → `GET /api/pipelines` again.

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `filterRuns` | `PipelineDashboard.jsx` | Name contains search text (any case), status matches, created between the dates |
| `sortRuns` | same | Copy then sort by `create_time`, newest or oldest first |
| `loadRuns`, `handleRefresh` | same | First load; Refresh (spinner + clear error + load) |
| `PipelineToolbar` | `PipelineToolbar.jsx` | Display-only controls; values and setters passed in as props |
| `formatTime`, `formatDuration`, `formatLabels` | `format.js` | UTC → local time; `411 → "6m 51s"`; labels → `key=value, ...` |

**Tests & checks.** Frontend only, no unit tests. Covered by lint and build ([6.2](#62-real-outputs)) and browser checks of every control on mock and real runs; see [6.3 Checks per part](#63-checks-per-part), row 1b.

**Problems we hit & fixes.**
- `.sort()` changes the list in place, "and React state must never be changed
  directly", so `sortRuns` copies first (`[...runs]`).
- A bare date string is read as UTC; adding `T00:00:00` / `T23:59:59.999` makes it local
  and includes both days.

**Link to other parts.** `format.js` is reused by 1c and 2b; the display-only child-file
rule is reused by every Module 2 display file.

**Demo script.** Type "demo" in search, pick FAILED, set a date range, toggle Newest /
Oldest, press Refresh. `curl -s http://localhost:8000/api/pipelines`.

**Be ready to answer.**
- *Why filter in the browser?* The backend already sends every run and a demo project has a handful, so filtering in JavaScript is instant and needs no new endpoint or cloud calls; while typing, the uvicorn log shows no new requests. With thousands of runs I'd move the filters to the server (`PipelineJob.list()` accepts `filter` and `order_by`) and add paging (from qa-prep.md).
- *Why sort by creation time, not start time?* A pending or queued run has no start time yet.
- *Why copy before sorting?* `.sort()` mutates the array, and React state must not be changed directly.
- *Why is the toolbar its own file?* `CLAUDE.md`: if a section passes ~200 lines, move a display-only part into its own file.

---

### Part 1c: Pipeline run details
**Goal.** PRD Module 1: "Clicking on a pipeline should display additional details
including: Execution graph (optional), Individual task names, Task status, Machine type
used by each task, Runtime per task, Pipeline parameters, Links to Cloud Logging."

**Approach we took.**
1. Backend: `GET /api/pipelines/{job_id}` with `job_details_to_dict`, `task_to_dict`,
   `machine_type_of` (one `CustomJob.get` per step), `logging_url`, `oldest_first`; mock
   details for the 3 runs.
2. Moved `StatusChip` to its own file; added `getPipelineDetails` to `api.js`.
3. Clicking a row opens `PipelineDetails.jsx`, which loads its own data.
4. Parameters and tasks tables in the dialog; `CLAUDE.md` exception for details dialogs.

**Why this way, not another.**
- Machine type comes from each step's custom job, because "The pipeline run doesn't store it".
- The dialog loads its own data "so the dashboard only has to remember which run is open".
- `key={selectedJobId}` gives "a fresh dialog (fresh state) for every run, so it never
  shows the previous run's data".
- Log links open the run's own time window, "not the default 'last 1 hour', so older runs
  don't show an empty page".
- The execution graph was not built: it is optional in the PRD, so it was skipped (from
  build plan). No further reason is recorded. (Built later in Part 1d.)

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `2a77b69` | 1c: GET /api/pipelines/{job_id} - tasks, machine types, parameters, Cloud Logging links | `backend/mock_data.json`, `backend/pipelines.py` | Details route and helpers; mock details | Backend route checkable with curl |
| `0e5ea06` | 1c: move StatusChip to its own file, add getPipelineDetails | `api.js`, `PipelineDashboard.jsx`, `StatusChip.jsx` | Shared chip; API function | Refactor + plumbing before the dialog |
| `0f8c259` | 1c: click a run to open its details dialog (loads its own data) | `PipelineDashboard.jsx`, `PipelineDetails.jsx` | Clickable rows; dialog with spinner / error | Dialog opening and loading |
| `3c2b7fa` | 1c: parameters and tasks tables in the details dialog; CLAUDE.md details-dialog rule | `CLAUDE.md`, `PipelineDetails.jsx` | Tables, log links; rule | Dialog content |

**Files created or changed.** New: `StatusChip.jsx`, `PipelineDetails.jsx`. Changed:
`pipelines.py`, `mock_data.json`, `api.js`, `PipelineDashboard.jsx`, `CLAUDE.md`.

**Data flow.** Row click → `setSelectedJobId(job_id)` → `<PipelineDetails key=... />`
mounts → `useEffect` → `getPipelineDetails(jobId)` → `GET /api/pipelines/{job_id}` →
mock: `pipeline_details[job_id]` or 404; real: `PipelineJob.get(job_id)` →
`job_details_to_dict()` → for each step `task_to_dict()` → `machine_type_of()` →
JSON → dialog tables. Shape (today, after 2a/2b added fields):
```json
{"job_id": "demo-training-pipeline-20261021170000", "run_id": "2222222222222222222",
 "create_time": "...Z", "status": "FAILED",
 "parameters": {"fail_on_purpose": true, "bucket": "demo-project-mlops"},
 "logging_url": "https://console.cloud.google.com/logs/query;query=...;timeRange=...%2F...?project=demo-project",
 "tasks": [{"task_name": "load-data", "status": "SUCCEEDED", "start_time": "...", "end_time": "...",
            "duration_seconds": 132, "machine_type": "e2-highmem-2", "custom_job_id": "...",
            "logging_url": "https://..."},
           {"task_name": "save-model", "status": "NOT_TRIGGERED", "duration_seconds": null,
            "machine_type": null, "logging_url": null, "...": "..."}]}
```

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `get_pipeline_details` | `backend/pipelines.py` | Route: mock or Vertex AI; 404 for a wrong ID, 502 for Google errors |
| `job_details_to_dict` | same | Run → parameters, log link, steps (skips the run's own "task") |
| `task_to_dict` | same | One step → status, times, runtime, machine type, log link |
| `machine_type_of` | same | `CustomJob.get(...)` → `workerPoolSpecs[0].machineSpec.machineType`; `None` if deleted |
| `logging_url` | same | Console Logs Explorer URL with encoded filter and whole-second time range |
| `oldest_first` | same | Steps by start time; never-started steps last |
| `PipelineDetails`, `ParametersTable`, `TasksTable`, `renderTaskLogs` | `PipelineDetails.jsx` | Dialog and its tables |
| `StatusChip` | `StatusChip.jsx` | Chip colour per status |

**Tests & checks.** No pytest test was written in 1c; two later tests touch the details route in mock mode: A10 `test_pipeline_details_now_include_status` and A4 `test_unknown_run_is_404` ([6.1](#61-test-inventory)). Covered by the three details curls and the 404 curl in [6.2](#62-real-outputs), plus Console log links and browser checks; see [6.3 Checks per part](#63-checks-per-part), row 1c.

**Problems we hit & fixes.**
- The Console hangs on fractional seconds in `timeRange`: use whole seconds
  (`CONSOLE_TIME_FORMAT`) and add 1 second to the end "so the last log line stays inside
  the window"; `/` between times written as `%2F`.
- A deleted custom job raised `NotFound`, which would "wrongly say 'Pipeline run not
  found'"; `machine_type_of` now catches it and returns `None`.
- Vertex AI lists the run itself as a task named after the Job ID; it is skipped.
- NOT_TRIGGERED steps have no custom job, so machine type and log link stay `None`
  (shown as "-").
- React shows nothing for `true` / `false`, so parameters use `String(value)`.

**Link to other parts.** 2a's `get_run_cost` calls `get_pipeline_details` directly to get
each step's machine type and runtime; 2a added `status` and 2b added `run_id` and
`create_time` to this response; 1d added `depends_on` to each task and the execution graph to the dialog.

**Demo script.** Click the FAILED run: show parameters (`fail_on_purpose: true`), the
NOT_TRIGGERED step, and open a "View logs" link.
`curl -s http://localhost:8000/api/pipelines/demo-training-pipeline-20261021170000`.

**Be ready to answer.**
- *Where does the machine type come from?* Each step runs as a Vertex AI CustomJob; we read `machineSpec.machineType` from it.
- *How are the log links built?* A Logs Explorer filter (`resource.type="ml_job"` + job ID for a step, `PipelineJob` + pipeline job ID for the run), URL-encoded, with the run's start/end as the time range.
- *Why does the dialog load its own data?* The dashboard only stores which run is selected; the dialog owns its loading/error state.
- *What does `key={selectedJobId}` do?* A new key makes React build a fresh dialog, so old data never flashes.
- *Is it slow for many steps?* One extra API call per step (`CustomJob.get`); fine for 3 steps.

---

### Part 1d: Execution graph
**Goal.** PRD Module 1: "Clicking on a pipeline should display additional details
including: Execution graph (optional), ...". 1c skipped the graph because it is optional;
1d builds it now that the deadline has moved to 16 Nov (`CLAUDE.md`, committed in `cdda664`).

**Approach we took.**
1. First a free, read-only look at a real run: a print-only script read
   `pipelineSpec.root.dag.tasks` of `sample-training-pipeline-20261028160441` and printed each
   task's `dependentTasks` (load-data none, train-model `["load-data"]`, save-model `["train-model"]`).
2. Backend (`cdda664`): `task_dependencies(job_dict)` in `pipelines.py` turns that DAG into
   `{task_name: [names it waits for]}`; `job_details_to_dict` calls it once and adds a sorted
   `depends_on` to each task (`[]` when unknown). Mock `pipeline_details` got the same field;
   tests G1–G3.
3. Frontend (`327313f`): new display-only `PipelineGraph.jsx`, shown in `PipelineDetails.jsx`
   under an "Execution graph" heading just above the Tasks table.

**Why this way, not another.**
| Decision | What we did | Not chosen | Why |
|---|---|---|---|
| Where the edges come from (D1) | The compiled pipeline spec's DAG (`dependentTasks`), already in the `PipelineJob` we load | Guessing the order from start / end times | Times only give an order, not who waits for whom (two parallel steps would look chained), and a NOT_TRIGGERED step has no times at all. The spec is what Vertex itself runs, and reading it costs no extra API call |
| Missing data (D2) | No `dependentTasks` → `[]`; no `pipelineSpec` → `{}`; unknown names ignored in the browser | Raising an error | The graph is optional: a run with odd data still shows its details, just with every task in the first column |
| Drawing (D3) | MUI `Box` columns, `Paper` boxes and a `→` between columns; "after: a, b" when a task waits for 2+ tasks | A graph library (React Flow, d3, dagre) | No new dependency to install and explain; a three-step line doesn't need drawn edges, and the caption keeps branching pipelines readable |
| Columns (D4) | `taskLevels`: column 0 with no dependencies, else 1 + the highest column of what it waits for; a plain loop repeated once per task | Recursion or a topological-sort library | A task can only start after everything it depends on; repeating the loop *n* times is enough for the longest chain and easy to explain |
| Colours (D5) | The existing `StatusChip` | New colours for the graph | Same green / red / blue / grey as the runs table, so the graph reads at a glance |

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `cdda664` | 1d: task dependencies in the pipeline run details (for the execution graph); deadline 16 Nov in CLAUDE.md | `backend/pipelines.py`, `backend/mock_data.json`, `backend/tests/test_pipeline_graph.py`, `CLAUDE.md` | `task_dependencies`, `depends_on` per task; mock field; G1–G3; deadline | Backend data checkable with curl and pytest before any screen work |
| `327313f` | 1d: execution graph in the pipeline details (task boxes coloured by status, in dependency order) | `frontend/src/sections/PipelineGraph.jsx`, `frontend/src/sections/PipelineDetails.jsx` | The graph and its place in the dialog | Display only, on data that was already checked |

**Files created or changed.** New: `PipelineGraph.jsx` (71 lines), `test_pipeline_graph.py`.
Changed: `pipelines.py` (222 → 232 lines; already over the ~200-line rule and accepted, see 4a D7),
`mock_data.json` (8 lines), `PipelineDetails.jsx` (5 lines), `CLAUDE.md` (deadline).

**Data flow.** Row click → `PipelineDetails` → `GET /api/pipelines/{job_id}` →
`PipelineJob.get` → `job.to_dict()` → `task_dependencies()` reads
`pipelineSpec.root.dag.tasks.<task>.dependentTasks` → each task in the response gets
`"depends_on"` → `<PipelineGraph tasks={details.tasks} />` → `taskLevels` → columns of boxes.
```json
"tasks": [{"task_name": "load-data",   "status": "SUCCEEDED",     "depends_on": [], "...": "..."},
          {"task_name": "train-model", "status": "FAILED",        "depends_on": ["load-data"]},
          {"task_name": "save-model",  "status": "NOT_TRIGGERED", "depends_on": ["train-model"]}]
```

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `task_dependencies` | `backend/pipelines.py` | Job dict → `{task: [names it waits for]}` from the spec's DAG; `{}` without a spec |
| `job_details_to_dict` | same | Now adds sorted `depends_on` to each task (still skips the run's own "task") |
| `taskLevels` | `PipelineGraph.jsx` | Column number per task, one right of its latest dependency |
| `TaskBox`, `PipelineGraph` | same | One task's box (name, "after:" caption, `StatusChip`); the columns with `→` between them; nothing for an empty list |

**Tests & checks.** G1–G3 ([6.1](#61-test-inventory)); fresh pytest (200 passed) and lint in
[6.2](#62-real-outputs); see [6.3 Checks per part](#63-checks-per-part), row 1d.
- Real read-only check (4 Nov, temporary uvicorn :8001 in real mode, then stopped):
  `curl -s http://localhost:8001/api/pipelines/sample-training-pipeline-20261028160441` →
  load-data SUCCEEDED `[]`, train-model FAILED `["load-data"]`, save-model NOT_TRIGGERED `["train-model"]`.
- Screen check (Rohit, 4 Nov, mock mode): the FAILED run `demo-training-pipeline-20261021170000`
  shows load-data SUCCEEDED → train-model FAILED → save-model NOT_TRIGGERED.

**Problems we hit & fixes.**
- The first run of the print-only script failed with `ModuleNotFoundError: No module named 'config'`
  (the script lived in the scratchpad, so `backend/` wasn't on the import path even with cwd
  `backend/`); it ran with `PYTHONPATH=.`.
- The first background uvicorn for the :8001 check started from the wrong folder
  (`../.venv/bin/uvicorn: No such file or directory`); started again with absolute paths.

**Link to other parts.** Uses 1c's details route, mock data, dialog and `StatusChip`, and 0c's
real runs. Nothing depends on it yet.

**Demo script.** Open the FAILED run: "the graph shows why save-model never ran": train-model
before it is red, so save-model stays grey (NOT_TRIGGERED).
`curl -s http://localhost:8000/api/pipelines/demo-training-pipeline-20261021170000` shows `depends_on`.

**Be ready to answer.**
- *Where do the arrows come from?* The compiled pipeline spec Vertex stores with each run: `pipelineSpec.root.dag.tasks.<task>.dependentTasks`. Nothing is guessed from times.
- *Why no graph library?* Not needed for a few steps; columns + `→` + an "after:" caption are enough and add no dependency.
- *What about parallel branches?* Tasks with the same column stack vertically; a task that waits for two shows "after: a, b".
- *What if a task names an unknown dependency?* It is ignored (`dep in levels`), so bad data can't crash the dialog.
- *Does it cost an extra API call?* No: the spec is part of the `PipelineJob` already loaded for the details.

---

### Part 1e: Unit tests for the Module 1 mapping
**Goal.** PRD deliverable 7 asks for "unit tests for core backend functionality". Module 1's
real-mode mapping in `pipelines.py` (how a Vertex AI `PipelineJob` becomes a row and a step becomes
a task row) had no unit tests: it was built in 1a–1c, before the test workflow (0e), and checked
only with curl and the browser. 1e closes that gap. Tests only: no app file changed.

**Approach we took.**
1. One new file, `backend/tests/test_pipelines.py`, in the same plain style as
   `test_pipeline_graph.py`: simple test functions and short "why" comments.
2. A tiny `FakeJob` class whose `to_dict()` returns a given dict stands in for a `PipelineJob`
   (and, in P10, for a `CustomJob`), because the code only ever calls `job.to_dict()`.
3. Tests that read `settings` set `project_id` = `demo-project` and `region` = `us-central1` with
   `monkeypatch.setitem`, so the results don't depend on `config.yaml`.
4. The expected values were agreed in the 1e prompt before writing (not derived from the code).
   All ten passed at the first run, so no value or app code needed a change.

**Why this way, not another.**
| Decision | What we did | Not chosen | Why |
|---|---|---|---|
| Fake job (D1) | `FakeJob` with only `to_dict()` | A saved real `job.to_dict()` JSON file, or `unittest.mock.MagicMock` | Small hand-written dicts show exactly which field each expected value comes from; no real IDs in the repo; a 5-line class is easier to explain than mock objects |
| Settings (D2) | `monkeypatch.setitem` on `settings` | Reading `config.yaml` | The real file differs per laptop and in CI; monkeypatch puts the old value back after each test |
| Google calls (D3) | `monkeypatch.setattr` on `pipelines.machine_type_of` (P7, P8) and on `pipelines.aiplatform.CustomJob.get` (P10) | A fake Vertex AI client | Only two functions touch Vertex AI here; replacing just them keeps the tests short. P7's replacement fails the test if called, which proves a step without a custom job never calls Vertex AI |
| `project_id` check (D4) | P5 compares the whole dict, with resource name `projects/123456/...` | Checking a few keys | Shows `project_id` comes from settings (`demo-project`), not the project NUMBER in the resource name, and catches any key added or renamed |
| Log link (D5) | P8 compares the full Cloud Logging URL with fractional run times | Checking that the URL contains the job ID | Pins the two 1c fixes: whole seconds (start rounded down, end + 1 s) and `%2F` between the times |

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `6bc951f` | 1e: unit tests for the Module 1 run and step mapping (job_to_dict, task_to_dict, trigger type, durations, log links) | `backend/tests/test_pipelines.py` | 10 tests P1–P10 (pipelines) | Tests only, one file |

**Files created or changed.** New: `backend/tests/test_pipelines.py` (176 lines). No app file changed.

**What each test pins down.**
| Test | Function | Behaviour |
|---|---|---|
| P1 | `last_part` | Job ID from a full resource name; `None` stays `None` |
| P2 | `short_status` | Drops `PIPELINE_STATE_`; task states such as `NOT_TRIGGERED` unchanged; `None` |
| P3 | `duration_seconds` | 450 s; fractions of a second parse (10 s); not started → `None` |
| P4 | `work_out_trigger_type` | Schedule beats the `trigger: api` label; `labels: None` doesn't crash → Manual |
| P5 | `job_to_dict` | Every field of a full FAILED run; `run_id` = billing label; `project_id` from settings |
| P6 | `job_to_dict` | PENDING run with only name and state: `run_id` falls back to the Job ID, `labels` `{}`, Nones |
| P7 | `task_to_dict` | NOT_TRIGGERED step: no machine type, custom job ID, link or duration, and no Vertex AI call |
| P8 | `task_to_dict` + `logging_url` | Ran step: custom job ID `444`, machine type, 82 s, exact Console link |
| P9 | `oldest_first` | Sorted by start time; never-started steps last |
| P10 | `machine_type_of` | Reads `jobSpec.workerPoolSpecs[0].machineSpec.machineType`; deleted job (`NotFound`) → `None` |

**Tests & checks.** P1–P10 (pipelines) ([6.1](#61-test-inventory)); fresh pytest (210 passed) and
lint in [6.2](#62-real-outputs); GitLab CI pipeline #6539 on `3e9dad0` passed with 210 tests
(6.4 item 46); see [6.3 Checks per part](#63-checks-per-part), row 1e.

**Problems we hit & fixes.**
- The first pytest run from Claude's side failed with `bad interpreter`: the laptop's `.venv`
  points to a Python outside the project folder, which the remote shell can't see. Claude ran the
  tests in a separate throwaway Python 3.11 venv built from `backend/requirements.txt` (210 passed),
  then Rohit re-ran `.venv/bin/pytest backend sdk -q` on the laptop: 210 passed (6.2).
- The commit left `.git/HEAD.lock` and `.git/objects/maintenance.lock` behind (the remote shell may
  not delete files in the folder); both were renamed to `.git/stale-*-lock` so later git commands
  work. The commit itself is complete.

**Link to other parts.** Tests 1a–1c's mapping (and 1c's `logging_url` fixes) with 0e's workflow;
fills the first row of [6.5 Test gaps](#65-test-gaps). Nothing depends on it.

**Demo script.** "Module 1's mapping is unit-tested without Google Cloud: a fake job's `to_dict()`
goes in, the exact row the dashboard shows comes out." `.venv/bin/pytest backend/tests/test_pipelines.py -v`.

**Be ready to answer.**
- *How do you test Vertex AI code without calling Vertex AI?* The code only uses `job.to_dict()`, so a 5-line `FakeJob` returning a dict is enough; the two functions that call Vertex AI are replaced with monkeypatch.
- *Why doesn't `project_id` come from the resource name?* The resource name holds the project NUMBER (`123456`); P5 proves the row uses the ID from settings.
- *How do you know a NOT_TRIGGERED step doesn't call Vertex AI?* P7 replaces `machine_type_of` with a function that fails the test if called.
- *Why compare the whole log URL?* It pins the two fixes from 1c: whole-second times and `%2F`; a fraction or a raw `/` makes the Console hang or ignore the range.
- *What is still not unit-tested in `pipelines.py`?* The still-running branches (they use the current time), `job_details_to_dict` on a real job and the 502 paths; see 6.5.

---

### Part 2a: Estimated cost (Approach 2)
**Goal.** PRD Module 2, Approach 2 – Estimated Cost: "calculate estimated cost based on:
Machine type, Number of CPUs, Memory, Accelerator type, Accelerator count, Execution
duration, Persistent disk size, Region pricing. The estimation engine should use
configurable pricing tables. Display: Estimated Cost, Estimated Compute Cost, Estimated
Accelerator Cost, Estimated Storage Cost, Estimation Confidence. Also display: Actual
Cost (if available), Estimated Cost, Difference, Percentage Error."

**Approach we took.**
1. Pricing table in `config.example.yaml` (asia-south1 list prices, checked 29 Oct
   2026); pure estimate functions in `costs.py`; 11 hand-checked unit tests;
   `conftest.py` so tests can import `costs`.
2. `GET /api/costs/{job_id}` that reuses `get_pipeline_details`; `status` added to the
   details response; `httpx` for `TestClient`; mock-mode API tests.
3. Cost Analysis screen: run picker, 5 summary cards, per-step table
   (`CostBreakdown.jsx`); each step now carries its machine type and runtime.

**Why this way, not another.**
- Estimate functions get `pricing` as an argument, "so the tests can use fixed agreed
  prices instead of config.yaml".
- The $0.03 run fee goes "inside Compute because the PRD only lists Compute / Accelerator
  / Storage" and those lines must add up to the total.
- A missing price counts as 0 and lowers confidence, instead of failing.
- No rounding in the backend: "the frontend rounds for display".
- The route calls `get_pipeline_details` as a plain function, so it "reuses 1c's mock
  mode and 404 / 502 handling".

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `5faf9b1` | 2a: pricing table in config + costs.py estimate functions with hand-checked unit tests | `backend/conftest.py`, `backend/costs.py`, `backend/tests/test_costs.py`, `config.example.yaml` | Pricing block; pure maths; 11 tests | Maths tested before any route |
| `6782bf3` | 2a: GET /api/costs/{job_id} - estimated cost per run, with mock-mode API tests | `costs.py`, `main.py`, `mock_data.json`, `pipelines.py`, `requirements.txt`, `tests/test_costs_api.py` | Route; `status` in details; httpx; API tests | Route checkable with curl and TestClient |
| `abeb3d8` | 2a: Cost Analysis section - estimated cost per run with per-step breakdown | `costs.py`, `tests/test_costs_api.py`, `api.js`, `CostAnalysis.jsx`, `CostBreakdown.jsx` | UI; `machine_type` / `duration_seconds` copied into each step's cost | UI on top of the working route |

**Files created or changed.** New: `costs.py`, `conftest.py`, `test_costs.py`,
`test_costs_api.py`, `CostBreakdown.jsx`. Changed: `config.example.yaml`, `main.py`,
`pipelines.py`, `mock_data.json`, `requirements.txt`, `api.js`, `CostAnalysis.jsx`.
Reuses the 1c task data (machine type + runtime per step).

**Data flow.** Cost Analysis opens → `getPipelines()` → newest run →
`loadCost(job_id)` → `getRunCost` → `GET /api/costs/{job_id}` → `get_run_cost()` →
`pipelines.get_pipeline_details()` → `estimate_run_cost(tasks, status, settings["pricing"])`
→ JSON → cards + table. Shape (estimate part):
```json
{"job_id": "...", "run_id": "...", "status": "SUCCEEDED", "billing_export_configured": true,
 "estimated_cost": 0.0479609, "compute_cost": 0.0442872, "accelerator_cost": 0,
 "storage_cost": 0.0036737, "currency": "USD", "pipeline_run_fee": 0.03, "confidence": "High",
 "tasks": [{"task_name": "load-data", "machine_type": "e2-highmem-2", "duration_seconds": 142,
            "compute_cost": 0.0049243, "accelerator_cost": 0, "storage_cost": 0.0012662,
            "total_cost": 0.0061905, "price_known": true}, "..."],
 "actual_cost": 0.0367768, "difference": 0.0111841, "percent_error": 30.41}
```

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `compute_cost_per_hour` | `backend/costs.py` | vCPUs × vCPU price + GB × memory price; `None` if unknown |
| `accelerator_cost_per_hour` | same | count × GPU price; 0 if none; `None` if unknown type |
| `storage_cost_per_hour` | same | default disk GB × disk price |
| `estimate_task_cost` | same | One step's compute / accelerator / storage / total and `price_known` |
| `work_out_confidence` | same | Low if a price is missing; Medium if still running; else High |
| `estimate_run_cost` | same | Adds steps + run fee; returns totals, confidence, per-step list |
| `compare_costs` | same | Difference = estimate − actual; % error = difference / actual × 100 |
| `get_run_cost` | same | `/api/costs/{job_id}` |
| `formatCost` | `CostAnalysis.jsx` (in `frontend/src/format.js` since `1e83d07`, Part 5) | 4 decimals, currency symbol, optional sign |
| `RunPicker`, `CostContent` | same | Run dropdown; spinner / error / empty / cost |
| `CostBreakdown`, `TaskCostTable` | `CostBreakdown.jsx` | Cards and per-step table |

**Tests & checks.** 17 tests: C1–C11 in `test_costs.py` (estimate maths with fixed agreed prices) and A1–A5, A10 in `test_costs_api.py` (mock-mode API), each with its hand calculation in [6.1 Test inventory](#61-test-inventory). Key numbers: e2-highmem-2 step = $0.15694/h; mock SUCCEEDED run = $0.04796091 (High). Fresh outputs (all passed, 30 Oct) in [6.2](#62-real-outputs); other checks in [6.3 Checks per part](#63-checks-per-part), row 2a.

**Problems we hit & fixes.**
- The details response had no run status, so confidence couldn't be worked out; `status`
  was added to `job_details_to_dict` and the mock details (`6782bf3`).
- `TestClient` needs `httpx` (added to `requirements.txt`).
- pytest couldn't `import costs` from `backend/tests/`; the empty `conftest.py` fixes the
  import path.
- The screen couldn't explain a step's cost; `machine_type` and `duration_seconds` are
  now copied into each step (`abeb3d8`).

**Link to other parts.** Depends on 1c (steps, machine types, runtimes, status). 2b keeps
the estimate when billing fails, compares it with the actual cost, and uses each step's
estimated share to allocate the actual cost.

**Demo script.** Open Cost Analysis, pick the SUCCEEDED run, read the 5 cards and the
per-step table; pick the RUNNING run (Medium).
`curl -s http://localhost:8000/api/costs/demo-training-pipeline-20261020143000`.

**Be ready to answer.**
- *Walk me through one step's cost.* (vCPUs × vCPU price + memory GB × GB price + GPUs × GPU price + disk GB × disk price) × runtime in hours.
- *Where does the run fee go?* Inside Compute, because the PRD lists only Compute / Accelerator / Storage; the screen shows it on its own "Run level" row.
- *What makes confidence Low?* A machine or GPU type missing from the pricing table (counted as 0).
- *Why not round in Python?* Rounding each step then adding would drift; the frontend rounds only for display.
- *How do you change prices?* Edit the `pricing` block in `config.yaml`; no code change.

---

### Part 2b: Exact cost from the billing export (Approach 1)
**Goal.** PRD Module 2, Approach 1 – Exact Cost (Billing Export): "Connect to BigQuery,
Query billing export tables, Filter billing records related to Vertex AI, Aggregate costs
by: Pipeline Run, Pipeline ID, Time Window. Display: Total Cost, Compute Cost, Storage
Cost, Network Cost (if applicable), Accelerator Cost, Currency, Billing Period. Support:
Cost breakdown by task, Daily cost trend, Monthly cost trend, Export to CSV." Plus
Approach 2's "Actual Cost (if available), Estimated Cost, Difference, Percentage Error".

**Approach we took.**
1. `billing.py` pure functions (SKU categories, per-row INR→USD, summary, per-task
   allocation, trends, partition windows) with 12 hand-checked tests.
2. BigQuery query (partition window + 100 MB cap) and exact cost inside
   `/api/costs/{job_id}`; mock billing rows copied from the trial export (IDs changed);
   estimate kept if billing errors; `run_id` and `create_time` added to the details.
3. `GET /api/cost-trends`: daily, monthly and per-pipeline totals for the last 90 days.
4. Screen: actual cost cards (INR + USD), signed difference and % error, allocated
   actual per step with a Run level fee row (`ActualCostCards.jsx`, `SummaryCard.jsx`).
5. Trend charts (Recharts), cost per pipeline table, CSV export of per-step cost and
   daily trend (`CostTrends.jsx`, `csv.js`).

**Why this way, not another.**
- Maths in plain functions, query separate, "so pytest can check them without Google".
- Each row converted with its own rate: "Never one average rate: a run's rows can come
  from days with different rates" (test t5 catches averaging).
- Per-task cost is allocated by estimated share, because "Billing rows carry no step name".
- Run fee kept at Run level: it "belongs to the run, not to a step".
- `_PARTITIONTIME` filter so "BigQuery reads only the days asked for, not the whole
  table"; `maximum_bytes_billed` so "BigQuery refuses a query that would bill more than
  100 MB instead of charging".
- Query parameters (`@run_id`, `@from_date`, `@to_date`) protect against SQL injection;
  the table name can't be a parameter, so it comes from `config.yaml`, "which only the
  owner edits".
- A billing error "must not hide the estimate", so `/api/costs/{job_id}` returns 200 with
  `actual_error`; `/api/cost-trends` returns 502 because "there is no estimate here to keep".
- `/api/cost-trends` has its own path because "/api/costs/trends would clash with
  /api/costs/{job_id}".
- Trends use UTC days "on purpose: the export and invoice months use UTC".
- CSV made in the browser "so no backend route is needed"; numbers unrounded "so a
  spreadsheet adds them up exactly".

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `656718a` | 2b: billing.py exact-cost functions (SKU categories, INR->USD per row, per-task allocation, trends) + hand-checked tests | `backend/billing.py`, `backend/tests/test_billing.py` | Pure maths + 12 tests | Maths tested before touching BigQuery |
| `cad4326` | 2b: exact cost per run in /api/costs/{job_id} (BigQuery query with partition window + 100 MB cap, mock billing rows from trial export, estimate kept on billing errors) | `billing.py`, `costs.py`, `mock_data.json`, `pipelines.py`, `tests/test_costs_api.py` | Query, `load_billing_rows`, `actual_cost_of_run`, `billing_configured`; 16 mock rows; `run_id` + `create_time` in details | Per-run exact cost in the API |
| `f6e1a3d` | 2b: GET /api/cost-trends - daily and monthly cost trend and cost per pipeline from the billing export (mock rows in mock mode) | `costs.py`, `tests/test_costs_api.py` | Trends route + 4 tests | Second route, all runs |
| `1cf1701` | 2b: exact cost on the Cost Analysis screen - actual cost cards (INR + USD), signed difference / % error, allocated actual per step with run-level fee row | `costs.py`, `test_costs.py`, `test_costs_api.py`, `ActualCostCards.jsx`, `CostAnalysis.jsx`, `CostBreakdown.jsx`, `SummaryCard.jsx` | UI for exact cost; `pipeline_run_fee` in the response | UI for the per-run route |
| `423196c` | 2b: cost trends (daily / monthly bar charts, cost per pipeline) and CSV export of per-step cost and daily trend | `package.json`, `package-lock.json`, `api.js`, `csv.js`, `CostAnalysis.jsx`, `CostBreakdown.jsx`, `CostTrends.jsx` | Recharts; trends UI; CSV | UI for the trends route + export |

**Files created or changed.** New: `billing.py`, `test_billing.py`,
`ActualCostCards.jsx`, `SummaryCard.jsx`, `CostTrends.jsx`, `csv.js`. Changed: `costs.py`,
`pipelines.py` (`run_id`, `create_time`), `mock_data.json` (`billing_rows`),
`CostAnalysis.jsx`, `CostBreakdown.jsx`, `api.js`, `package.json`.

**Data flow (one run).** Run picked → `GET /api/costs/{job_id}` → `get_run_cost()` →
estimate (2a) → `actual_cost_of_run(details, estimate)` → `billing_configured()` →
`load_billing_rows(run_id, create_time)` → mock: rows with that `run_id`; real:
`run_partition_window(create_time)` → `query_billing_rows(...)` → BigQuery →
`summarize_billing_rows(rows)` → `allocate_to_tasks(rows, estimate["tasks"])` →
`compare_costs(estimate, total_cost_usd)` → JSON. The `actual` part:
```json
"actual": {"total_cost": 3.53016, "compute_cost": 3.399001, "storage_cost": 0.131159,
  "network_cost": 0, "accelerator_cost": 0, "currency": "INR", "total_cost_usd": 0.0367768,
  "credits": -3.53016, "billing_period": "October 2026", "usage_start": "...Z", "usage_end": "...Z",
  "tasks": [{"task_name": "load-data", "actual_cost": 0.2242, "actual_cost_usd": 0.0023357}, "...",
            {"task_name": "Run level", "actual_cost": 2.879663, "actual_cost_usd": 0.03}]},
"actual_error": null
```
**Data flow (trends).** Section opens → `getCostTrends()` → `GET /api/cost-trends` →
`load_all_billing_rows()` (real: `trends_partition_window(date.today())`, all runs) →
`daily_trend`, `monthly_trend`, `cost_per_pipeline` →
`{"billing_export_configured": true, "currency": "INR", "daily": [{"date": "2026-10-20", "cost": 3.53016, "cost_usd": 0.0367768}, ...], "monthly": [{"month": "2026-10", ...}], "per_pipeline": [{"pipeline": "demo-training", "runs": 4, "cost": 14.033068, "cost_usd": 0.1461949}]}`.

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `cost_category` | `backend/billing.py` | SKU text → accelerator / network / storage / compute (most specific first) |
| `is_run_fee` | same | "pipeline job count" SKU = the per-run fee |
| `row_cost_usd` | same | `cost / currency_conversion_rate` for one row |
| `billing_period_label` | same | `"202610"` → `"October 2026"` |
| `summarize_billing_rows` | same | Totals per category, currency, USD, credits, period, usage window |
| `allocate_to_tasks` | same | Non-fee cost split by estimated share; fee (or everything, if all estimates are 0) at Run level |
| `add_up_by`, `daily_trend`, `monthly_trend`, `cost_per_pipeline` | same | Totals per day / month / pipeline (with run count) |
| `run_partition_window`, `trends_partition_window` | same | Date windows for `_PARTITIONTIME` |
| `query_billing_rows` | same | Parameterised BigQuery query with byte cap → list of row dicts |
| `billing_configured`, `load_billing_rows`, `load_all_billing_rows`, `actual_cost_of_run`, `get_cost_trends` | `backend/costs.py` | Settings-aware glue and the trends route |
| `ActualCostCards`, `formatPercent`, `actualCaption` | `ActualCostCards.jsx` | Exact-cost cards, `+30.41%`, credits caption |
| `tableRows`, `exportStepCosts` | `CostBreakdown.jsx` | Same rows for table and CSV, incl. Run level |
| `CostTrends`, `TrendChart`, `exportDailyTrend` | `CostTrends.jsx` | Charts, per-pipeline table, CSV |
| `toCsv`, `downloadCsv` | `csv.js` | Quote every cell; download as a file |

**Tests & checks.** 20 tests: B1–B12 in `test_billing.py` (billing maths with hand-made rows) and A6–A9, A11–A14 in `test_costs_api.py` (exact cost, trends and error paths in mock mode), each with its hand calculation in [6.1 Test inventory](#61-test-inventory). Key numbers: mock SUCCEEDED actual ₹3.530160 = $0.03677681, difference +$0.01118410, +30.41%. Fresh outputs (all passed, 30 Oct) in [6.2](#62-real-outputs); the real BigQuery query on the trial export is in [6.4](#64-checks-i-ran-myself-cloud) items 8–10; see [6.3 Checks per part](#63-checks-per-part), row 2b.

**Problems we hit & fixes.**
- Billing rows can have different exchange rates on different days → convert row by row;
  the query also groups by rate and day "keeps rows with different exchange rates apart".
- A run's billing rows can arrive late ("the billing export can lag up to a day behind a
  run") → no rows means `actual: null` with an info message, not an error; the partition
  window reaches 5 days after the run.
- A BigQuery failure would have hidden the estimate → `actual_cost_of_run` catches it and
  returns `actual_error`.
- `/api/costs/trends` would clash with `/api/costs/{job_id}` → separate `/api/cost-trends`.
- Mock rows have no date window "so the tests don't depend on today's date".
- Run picker race: "Disabled while a cost is loading, so a slow answer for an old run can
  never overwrite the cost of a newer one"; `loadCost` clears the old cost first.

**Link to other parts.** Depends on 1a/1c (`run_id`, `create_time`, steps) and 2a (estimate,
per-step totals, `compare_costs`). `formatCost` "moves to format.js when a second section
(Module 5 deployment cost) needs it" — it did in `1e83d07` (Part 5); the cost display files now
import it instead of receiving it as a prop.

**Demo script.** Cost Analysis → SUCCEEDED run: Estimated cards, Exact cost cards (₹ and ≈ $,
credits), Difference +$0.0112, % error +30.41%, per-step table with Run level row, Export
CSV; scroll to the trends charts and per-pipeline table; Export CSV.
`curl -s http://localhost:8000/api/cost-trends`.

**Be ready to answer.**
- *How do you find a run's billing rows?* Vertex AI adds the label `vertex-ai-pipelines-run-billing-id` to billing rows; we match it with the run's `run_id`.
- *How do you keep BigQuery costs low?* `_PARTITIONTIME` limits the days read, and `maximum_bytes_billed = 100 MB` makes BigQuery refuse anything bigger (worst case about $0.0006).
- *How is cost per task possible if billing has no task names?* It's an allocation: the run's non-fee cost is split by each step's share of the estimate; the fee stays at Run level. The screen says so.
- *Why compare in USD?* The estimate is in USD; each billing row is converted with its own day's rate.
- *Why is the estimate higher than actual?* The fee matches almost exactly ($0.0300 vs $0.03); the gap is machine time: estimated $0.0180 vs billed $0.0068 on the mock run. On a real trial run the portal showed estimate $0.0606 vs actual $0.0368 (+64.9%): the estimate counts about 11.7 machine-minutes (Vertex's step runtimes), billing about 2.6, so most likely billing counts only the time a step's machine is running, not provisioning and tear-down. That is a conclusion from the numbers, not something Google states; the estimate formula was left unchanged on purpose (from qa-prep.md).

### Part 2c: GPU and boot disk per step in the estimate
**Goal.** Finish the PRD Module 2, Approach 2 inputs "Accelerator type, Accelerator count,
Persistent disk size": read them from each step's custom job instead of assuming no GPU
and a fixed 100 GB disk. Backend only.

**Approach we took.**
1. `pipelines.py`: `machine_spec_of` replaces `machine_type_of`. Still one
   `aiplatform.CustomJob.get` per step, but it now returns machine type, accelerator type,
   accelerator count, boot disk type and boot disk size from `workerPoolSpecs[0]`.
   `task_to_dict` puts all five in the task dict.
2. `costs.py`: `storage_cost_per_hour` uses the step's own disk; `estimate_task_cost` gets
   optional `disk_type` / `disk_size_gb`; `estimate_run_cost` passes them and copies
   `accelerator_type`, `accelerator_count` and `boot_disk_size_gb` into each step's cost row.
3. `mock_data.json` (`pipeline_details` only): every task that ran gets no GPU and a
   100 GB pd-ssd disk; NOT_TRIGGERED tasks get null / 0 / null / null.

**Why this way, not another.**
- Same single `CustomJob.get` as before, so no extra Vertex AI calls.
- "Older runs or missing data fall back to Vertex's default disk", so old runs and the
  mock still give the same estimate.
- `ACCELERATOR_TYPE_UNSPECIFIED` becomes `None`: Vertex writes that placeholder when a
  step has no GPU.
- A disk type with no price counts as 0 and sets `price_known` false (confidence Low),
  the same rule as a missing machine price.
- A NOT_TRIGGERED step has no custom job, so it gets empty values and never calls
  Vertex AI (`no_machine_spec()`).
- New arguments are optional keywords at the end, so existing callers and tests keep working.

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `8c04f92` | 2c: estimated cost reads each step's GPU and boot disk from its custom job (PRD: accelerator type/count, disk size) | `backend/pipelines.py`, `backend/costs.py`, `backend/mock_data.json`, `backend/tests/test_costs.py`, `backend/tests/test_pipelines.py` | `machine_spec_of`; per-step disk in the storage cost; GPU / disk in each cost row; mock fields; C12–C14 new, P7 / P8 / P10 (pipelines) updated | One small backend change, checked against the real run before and after |

**Files created or changed.** Changed: `pipelines.py` (232 → 251 lines), `costs.py` (232
lines), `mock_data.json`, `test_costs.py`, `test_pipelines.py`. No frontend changes.

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `machine_spec_of` | `backend/pipelines.py` | Machine type, GPU type/count, boot disk type/size of one custom job; empty values if the job was deleted |
| `no_machine_spec` | same | Empty spec (None, GPU count 0) for a step with no custom job |
| `storage_cost_per_hour` | `backend/costs.py` | Step's disk GB × disk price; default disk if unknown; `None` if the disk type has no price |
| `estimate_task_cost` | same | Now also takes `disk_type` / `disk_size_gb` |

**Tests & checks.** 210 → 213 passed. New in `test_costs.py`:
C12 (50 GB pd-ssd, 1 h e2-highmem-2: storage 0.01605, total 0.14089), C13 (n1-standard-4 +
1 T4, 30 min, default disk: total 0.382875), C14 (pd-balanced: storage 0, total 0.12484,
`price_known` false); hand calculations in [6.1 Test inventory](#61-test-inventory), fresh
outputs in [6.2](#62-real-outputs). Updated in `test_pipelines.py`:
P7, P8, P10 (pipelines) for the five spec fields. Lint clean (4 Nov).

Real read-only check on `sample-training-pipeline-20261028160441` (temporary :8001, 4 Nov):
load-data and train-model = e2-highmem-2, no GPU (None, 0), pd-ssd 100 GB; save-model
(NOT_TRIGGERED) = None / 0 / None / None. Estimate before and after the change identical:
0.070325 (compute 0.062077, accelerator 0, storage 0.008248; steps 0.031475, 0.008850, 0).

**Link to other parts.** Builds on 1c (`task_to_dict`) and 2a (estimate maths). 2b's
allocation of the actual cost uses the estimated shares, so it follows automatically.

**Be ready to answer.**
- *Where do GPU and disk come from?* Each step's custom job (`jobSpec.workerPoolSpecs[0]`):
  `machineSpec` and `diskSpec`.
- *What if the job has no disk info?* It falls back to the default disk in config (100 GB pd-ssd).
- *Did the real estimate change?* No: our steps use no GPU and the default 100 GB pd-ssd, so
  0.070325 stays the same.

---

### Part 3a: Logging SDK
**Goal.** PRD Module 3 – Production Logging SDK: "Develop a reusable Python MLOps SDK that
can be integrated into every Vertex AI pipeline component. The SDK should simplify
standardized logging across all pipeline components while enabling end-to-end traceability
in Cloud Logging." API: "initialize_logger(...), log_info(...), log_warning(...),
log_error(...), log_exception(...)". Every entry captures GCP, Pipeline, Component,
Execution and Correlation information plus custom metadata. Features: "Write structured JSON
logs, Push logs to Cloud Logging, Support INFO/WARNING/ERROR/DEBUG levels, Capture Python
exceptions with stack traces, Automatically include execution context, Support configurable
log verbosity, Be reusable across all Vertex AI pipeline components". The PRD's "UI
Integration" list (view, filter, search logs in the portal) is Part 3b.

**Approach we took.**
1. `sdk/mlops_logger.py`: `initialize_logger(...)` collects the step's context once;
   `log_debug/info/warning/error` and `log_exception` print one JSON line per call to
   stdout; standard library only; 15 unit tests.
2. `sdk/pyproject.toml`: makes the SDK pip-installable (`mlops-logger` 0.1.0, one module);
   wheel build and install checked in a scratch venv.
3. `pipelines/sample_pipeline.py`: all three steps log through the SDK. KFP's
   `embedded_artifact_path` copies `mlops_logger.py` into every step; five extra string
   inputs (`log_level`, `job_resource_name`, `run_id`, `task_name`, `task_id`) come from KFP
   placeholders via `logging_inputs()`; new `log_level` pipeline parameter and `--debug` flag;
   each step body is wrapped in `try / except: log_exception(...); raise`.
4. One real run by Rohit on 31 Oct (`--fail --debug`) to see the lines in Cloud Logging.
5. What the run showed went into the SDK docstring ("FIELD SOURCES ... Verified on a real
   Vertex AI run"); `project_id` is now passed from `config.yaml`, because Vertex's env var
   holds the project number; 1 more test (16).

**Why this way, not another.**
| Choice | Used | Not used | Why |
|---|---|---|---|
| How logs reach Cloud Logging | One JSON line on stdout. Vertex sends a step's stdout to Cloud Logging (resource.type `ml_job`, `resource.labels.job_id` = the step's custom job); a JSON line becomes `jsonPayload`, its `"severity"` becomes the entry's level and is removed from `jsonPayload` (so `execution.log_level` is the copy that stays) | `google-cloud-logging` client in each step | The client is an extra package in every step, makes network calls, must flush before the step exits, and writes to a separate log, so 1c's per-step log links (filtered on the custom job) wouldn't show it. Kept as the fallback if a runtime didn't parse JSON on stdout |
| How the SDK gets into a step | KFP `embedded_artifact_path=SDK_FILE` (needs `kfp>=2.17.3`) | Artifact Registry Python repo + `pip_index_urls`; custom base image | Embedding needs no package publishing and no image build for a demo. Artifact Registry is the production choice (versioned package); a custom image means a rebuild for every SDK change. `pyproject.toml` already makes the AR route possible |
| Pipeline Run ID | `dsl.PIPELINE_JOB_ID_PLACEHOLDER` | Inventing our own ID | On Vertex it is the run's billing ID, the same Run ID 1a shows (seen on the real run) |
| Log level | `log_level` pipeline parameter (`--debug` → DEBUG); env var `MLOPS_LOG_LEVEL` overrides | Hard-coded level | PRD "configurable log verbosity"; the env var "wins so verbosity changes without code changes" |
| Logging failures | `write_log` never raises; metadata server read has a 1 s timeout and returns None on any error | Letting errors through | "logging must not break a pipeline step"; works off GCP (tests, laptop) |
| Step failures | `log_exception(...)` then `raise` | Swallowing the error | Re-raise "so Vertex still marks the step FAILED" |

Decisions made by Rohit on 30 Oct, chosen strictly by the PRD: Run ID from the KFP placeholder
(**1a**), embed the SDK (**2a**), one `--fail --debug` rerun to check it (**3a**).

Null on purpose: `task_retry_count` (Vertex doesn't tell a step its attempt number),
`experiment_name` (the run has no experiment), `request_id` (only online requests have one),
`machine_type` inside Vertex steps (see Problems). Sizes accepted above the ~200-line rule:
`mlops_logger.py` 210 lines, `sample_pipeline.py` 245 (kept readable; the three
`initialize_logger` calls are written out in full).

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `a7ca94f` | 3a: logging SDK (sdk/mlops_logger.py): structured JSON logs to stdout for Cloud Logging + 15 unit tests | `sdk/mlops_logger.py`, `sdk/test_mlops_logger.py` | SDK + tests S1–S15 | SDK tested on its own before any pipeline uses it |
| `e403a64` | 3a: make the logging SDK pip-installable (sdk/pyproject.toml, wheel install checked) | `sdk/pyproject.toml`, `.gitignore` | Packaging; `sdk/build/`, `*.egg-info/` ignored | "Reusable" deliverable, separate from the code |
| `421e3a6` | 3a: sample pipeline steps log through the SDK (embedded with embedded_artifact_path, log_level parameter, --debug flag) | `pipelines/sample_pipeline.py`, `pipelines/requirements.txt` | `print()` → SDK calls; placeholders; `--debug`; `kfp>=2.17.3,<3` | First real user of the SDK; compile-checked before the paid run |
| `747bb0a` | 3a: record field sources verified on a real run; pass project_id from config (Vertex's env var holds the project number) + 1 test | `sdk/mlops_logger.py`, `sdk/test_mlops_logger.py`, `pipelines/sample_pipeline.py` | Docstring only in the SDK; `project_id` parameter; S16 | Fixes what the real run showed |

**Files created or changed.** New: `sdk/mlops_logger.py`, `sdk/test_mlops_logger.py`,
`sdk/pyproject.toml`. Changed: `pipelines/sample_pipeline.py`, `pipelines/requirements.txt`,
`.gitignore`.

**Data flow (one step).** `sample_pipeline.py --fail --debug` → `compile_pipeline()` (KFP
puts `mlops_logger.py` into each step's command as a base64 archive,
`__KFP_EMBEDDED_ARCHIVE_B64`) → `submit_pipeline()` with `parameter_values` `bucket`,
`project_id`, `fail_on_purpose`, `log_level: "DEBUG"` → Vertex fills the placeholders
(`{{$.pipeline_job_resource_name}}`, `{{$.pipeline_job_uuid}}`, `{{$.pipeline_task_name}}`,
`{{$.pipeline_task_uuid}}`) → in the step: `import mlops_logger` →
`initialize_logger(...)` (`parse_job_resource_name` → region + job ID; metadata server →
service account; `trace_id` = new random ID) → `log_info(...)` → `write_log` (level filter) →
`build_entry` → `print(json.dumps(entry))` → stdout → Cloud Logging entry (`ml_job`) with
`jsonPayload`. The ERROR line from the real run (abridged; `…` = shortened, IDs replaced by
placeholders):
```json
{"severity": "ERROR", "message": "Training failed",
 "gcp": {"project_id": "<PROJECT_NUMBER>", "region": "asia-south1",
         "service_account": "mlops-pipeline-sa@<PROJECT_ID>.iam.gserviceaccount.com"},
 "pipeline": {"pipeline_name": "sample-training-pipeline", "pipeline_run_id": "<RUN_ID>",
              "pipeline_job_id": "sample-training-pipeline-20261031125538",
              "pipeline_template": "sample-training-pipeline", "experiment_name": null},
 "component": {"component_name": "train_model", "component_id": "comp-train-model",
               "task_id": "<TASK_ID>", "task_name": "train-model", "task_retry_count": null},
 "execution": {"timestamp": "2026-10-31T…Z", "log_level": "ERROR", "duration_seconds": 3.895,
               "machine_type": null, "hostname": "cmle-training-workerpool0-…",
               "container_image": "python:3.11-slim"},
 "correlation": {"correlation_id": "sample-training-pipeline-20261031125538", "trace_id": "…", "request_id": null},
 "metadata": {"business_unit": "mlops-demo", "model_version": "1"},
 "stack_trace": "Traceback (most recent call last): … ValueError: Deliberate failure (fail_on_purpose=True) for the dashboard demo"}
```
In Cloud Logging the entry's level is ERROR and `severity` is gone from `jsonPayload`.
`project_id` shows the project **number** because this run was before `747bb0a`.

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `initialize_logger` | `sdk/mlops_logger.py` | Collects GCP / pipeline / component / execution / correlation context once into `_state` |
| `log_debug`, `log_info`, `log_warning`, `log_error` | same | One JSON line at that level; keyword arguments become metadata |
| `log_exception` | same | ERROR with `stack_trace` from `traceback.format_exc()` (only inside an `except`) |
| `write_log`, `build_entry` | same | Level filter, entry assembly, `json.dumps(default=str)`; never raises |
| `resolve_level` | same | `MLOPS_LOG_LEVEL` > argument > INFO; unknown level → ValueError |
| `parse_job_resource_name` | same | `projects/<n>/locations/<region>/pipelineJobs/<job>` → region + job ID |
| `component_id_for` | same | `train_model` → `comp-train-model` (KFP's naming) |
| `read_metadata_server`, `gcp_info`, `execution_info` | same | Service account and machine type from the metadata server; project ID fallback from `CLOUD_ML_PROJECT_ID` |
| `logging_inputs` | `pipelines/sample_pipeline.py` | `log_level`, `project_id` and the four KFP placeholders for each task |

**Tests & checks.** 16 tests S1–S16 in `sdk/test_mlops_logger.py` (pure, stdout captured, fake
metadata server), each listed in [6.1 Test inventory](#61-test-inventory); 53 tests in total
pass (fresh output in [6.2](#62-real-outputs)). The pipeline file was compile-checked, and a
print-only check of `sample_pipeline.json` confirmed the 3 component keys, the embedded archive
and `import mlops_logger` in every step, the 4 placeholders, `log_level` and `project_id` on
every task. The Cloud Logging side was checked by one real run: [6.4](#64-checks-i-ran-myself-cloud)
items 12–13; see [6.3](#63-checks-per-part), row 3a.

**What the real run showed** (31 Oct, job `sample-training-pipeline-20261031125538`,
`--fail --debug`, about $0.04). Five SDK lines in Cloud Logging: load-data DEBUG "Dataset
columns", INFO "Loaded iris dataset"; train-model INFO "Training started", WARNING
"fail_on_purpose is set, so this step will fail on purpose", ERROR "Training failed" with the
stack trace above. Verified: `pipeline_run_id` `<RUN_ID>` = the run's billing ID
(label `vertex-ai-pipelines-run-billing-id`, the same Run ID as the dashboard); `task_id`
`<TASK_ID>` (Vertex's numeric task ID); region asia-south1; `component_id`
comp-train-model; service account from the metadata server; hostname
`cmle-training-workerpool0-…`; `duration_seconds` 3.895 on the ERROR line.

**Check during the RUNNING run** (open item from 1c, done in the browser while the run was
running). Steps that haven't started yet **are** listed in the details dialog, status PENDING,
with "-" for machine type, times and logs; parameters showed `log_level` DEBUG. Two PENDING
steps can appear out of order (save-model before train-model), because `oldest_first` puts
not-started steps last without ordering them among themselves; left as is.

**Problems we hit & fixes.**
- `embedded_artifact_path` isn't in kfp 2.7 → `pipelines/requirements.txt` raised to
  `kfp>=2.17.3,<3` ("tested with 2.17.3").
- Module constants don't exist inside a step (only the function's own code runs there) → the
  pipeline name, template and image are literals in each `initialize_logger` call, with a
  comment that they must match `@dsl.pipeline` and `BASE_IMAGE`.
- `CLOUD_ML_PROJECT_ID` inside a step holds the project **number** → `747bb0a` passes
  `project_id` from `config.yaml` as a pipeline parameter (compiled and unit-tested by S16,
  not yet seen on a real run).
- The metadata server's `instance/machine-type` returns nothing inside a Vertex step (it runs on
  a GKE node) → `machine_type` is null there; the portal's details view gets `e2-highmem-2`
  from the step's custom job (1c `machine_type_of`).
- Vertex adds its own `jsonPayload.levelname` ("INFO" for every stdout line, "ERROR" for
  stderr); it isn't ours and isn't the entry's level → 3b must filter on the entry's
  `severity`, not `levelname` (also in the SDK docstring).
- Test helper `std_init` always set `CLOUD_ML_PROJECT_ID`, so S16 couldn't have caught the env
  var winning → `std_init` got a `project_env` parameter.

**Link to other parts.** Depends on 0c (sample pipeline, `mlops-pipeline-sa` with
`logging.logWriter`), 1a (Run ID meaning: billing ID) and 1c (per-step log links filter on the
`ml_job` custom job, which is where the SDK lines land). Used by 3b (the log viewer reads these
field names).

**Demo script.** Show a step in `sample_pipeline.py` (`import mlops_logger`,
`initialize_logger`, `try / except / log_exception / raise`). In the Cloud Logging Console run
`jsonPayload.pipeline.pipeline_job_id="<JOB_ID>"`: five lines with DEBUG / INFO / WARNING /
ERROR levels; expand the ERROR entry to show `jsonPayload` with every group and the stack
trace. Then `.venv/bin/pytest sdk -q` (16 passed).

**Be ready to answer.**
- *How do logs get to Cloud Logging without a client library?* Vertex sends each step's stdout to Cloud Logging; a JSON line becomes `jsonPayload` and its `severity` becomes the entry's level.
- *How does a step know its run and task IDs?* KFP placeholders (`dsl.PIPELINE_JOB_ID_PLACEHOLDER` etc.) are passed as inputs; Vertex fills them in at run time. The run ID is the billing ID, the same one the dashboard shows.
- *Why is machine type null in the logs?* The metadata server returns nothing inside a Vertex step (GKE node); the portal reads the machine type from the step's custom job instead.
- *How would you ship the SDK in production?* Publish the wheel (`pyproject.toml` is ready) to an Artifact Registry Python repo and install it with `packages_to_install` + `pip_index_urls`; embedding is the demo shortcut.
- *What if logging itself fails?* `write_log` catches everything and writes one line to stderr, so a logging bug never fails a step; real step errors are logged with `log_exception` and re-raised so Vertex marks the step FAILED.

### Part 3b: Logging Viewer
**Goal.** PRD Module 3 – UI Integration: "For every pipeline execution, users should be able
to: View recent logs, Filter logs by task, Search log messages, Filter by severity, View
structured JSON payload, Navigate to Cloud Logging." The SDK half (3a) writes the lines; 3b
reads them back into the portal.

**Approach we took.**
1. `backend/logs.py` pure functions first, with 12 unit tests (L1–L12): the Cloud Logging
   filter for one run, the API filter with a start time, task names by custom job ID, readable
   one-line messages for Vertex's state-change events, and entry → row.
2. `GET /api/logs/{job_id}` in the same file: one Cloud Logging call per run (newest 500),
   rows returned oldest first; mock entries in `mock_data.json` modelled on the real run;
   7 mock-mode API tests (A1–A7); one real curl check on a temporary uvicorn (:8001).
3. API tests moved to their own file when `test_logs.py` reached 234 lines.
4. `RunPicker` moved out of `CostAnalysis.jsx` into a shared file; `getRunLogs` in `api.js`.
5. `LogViewer.jsx` section + display-only `LogTable.jsx`: run picker, logs table, "Open in
   Cloud Logging" button.
6. Speed fix after measuring ~8–9 s in the browser: one page of up to 500 entries
   (`page_size=500`).
7. Filters in the browser (task, minimum severity, message search) with a display-only
   `LogToolbar.jsx`.
8. Click a row → `LogPayloadDialog.jsx` with the structured JSON payload and the stack trace
   as readable text.

**Why this way, not another.**
| Choice | Used | Not used | Why |
|---|---|---|---|
| Which logs (D1) | Every entry of the run: run-level entries (`resource.type="aiplatform.googleapis.com/PipelineJob"`, `pipeline_job_id` label) **plus** each step's entries (`resource.type="ml_job"`, `job_id` label = the step's custom job), the same filters as 1c's links | Only SDK lines (`jsonPayload.pipeline.pipeline_job_id="<JOB_ID>"`, the 3a cheat-sheet filter) | Older runs from before the SDK have no SDK lines and would show nothing; Vertex's own run and task events (RUNNING, FAILED with the error) also matter. On the real run only 5 of 169 entries are SDK lines |
| How many calls (D2) | One Cloud Logging call per run (newest 500, one page); filters run in the browser like 1b | A query per filter change | "The backend sends the run's entries once, so filters cost no extra Cloud Logging calls" (`LogViewer.jsx`); a load takes ~4–5 s, so instant filters matter |
| Severity filter (D3) | A minimum level, like Logs Explorer ("Warning" shows WARNING and everything worse), on the entry's top-level `severity` | Exact-level match; `jsonPayload.levelname` | Vertex adds `levelname` "INFO" to every stdout line (3a finding), so it says nothing about the real level; the SDK's ERROR line has `levelname` "INFO" |
| JSON payload (D4) | Click a row → dialog with the whole `jsonPayload`, plus `stack_trace` again as plain text | Expanding rows inline; a separate page | Same pattern as 1c's row click; inside the JSON the trace's line breaks show as `\n`, so it is shown again "as plain text that reads like a normal Python traceback" |
| Cloud Logging link (D5) | One link per run, with the viewer's own filter (without the timestamp) and a time range run creation → now | Links per task | 1c's per-task links already exist in the details dialog; the Console link "carries its own time range" (`logs.py`) |
| Order (D6) | Load the newest 500 (`DESCENDING` + `max_results`), then `entries.reverse()` to show oldest first | Newest first | Keeps the newest when a run has more than 500; "many lines share one timestamp and multi-line output such as a traceback would read upside down" newest first (`logs.py`) |
| Entry format | `entry.to_api_repr()`: the same JSON as `gcloud logging read --format=json` | The client's `LogEntry` objects | "Real and mock entries go through the same entry_to_dict" (`logs.py`), and mock entries can be copied from `gcloud` output |
| Client creation | Inside `read_log_entries` | At import | "So mock mode and the tests never need Google credentials (same as billing.py's query)" |
| Step name of run-level events | "Run level" (`RUN_LEVEL`) for every entry without a `job_id` label | Matching Vertex's event task names to steps | Vertex names tasks in its events by display name ("Train model"), "so they can't be matched to a step reliably"; same wording as 2b's Run level cost row |
| Run picker | Shared `RunPicker.jsx` | A second copy in the Log Viewer | `CLAUDE.md`: a small component used by two files gets its own display-only file |

Decisions D1–D6 were agreed by Rohit on 1 Nov (he took the chat's defaults).

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `d0b35d9` | 3b: logs.py pure functions (Cloud Logging filter for one run, readable messages for Vertex run events, entry -> row with task name and severity) + 12 unit tests | `backend/logs.py`, `backend/tests/test_logs.py` | Pure functions, no route; L1–L12 | Logic tested on real-shaped entries before any Google call |
| `21faff2` | 3b: GET /api/logs/{job_id} - newest 500 Cloud Logging entries of a run, shown oldest first; mock entries modelled on a real run + 7 mock-mode API tests | `backend/logs.py`, `backend/main.py`, `backend/mock_data.json`, `backend/tests/test_logs.py` | `read_log_entries`, `load_raw_entries`, `get_run_logs`; router in `main.py`; `logs` + `_logs_note` mock data; A1–A7 | The route works in mock mode and against the real run (curl on :8001) before any UI |
| `0b1a97e` | 3b: move the Log Viewer API tests to test_logs_api.py (same split as test_costs / test_costs_api) | `backend/tests/test_logs.py`, `backend/tests/test_logs_api.py` | Tests moved unchanged (only the class docstring reworded) | `test_logs.py` was 234 lines, over the ~200-line rule |
| `b201000` | 3b: move RunPicker to its own shared file (Cost Analysis and Log Viewer both use it) + getRunLogs in api.js | `frontend/src/sections/RunPicker.jsx`, `frontend/src/sections/CostAnalysis.jsx`, `frontend/src/api.js` | `RunPicker` moved unchanged; `getRunLogs(jobId)` | No visible change; checked on its own before the new section uses it |
| `573082b` | 3b: Log Viewer section - run picker, recent logs table (time, severity, task, message), Cloud Logging link | `frontend/src/sections/LogViewer.jsx`, `frontend/src/sections/LogTable.jsx` | Placeholder replaced; display-only table | PRD "View recent logs" + "Navigate to Cloud Logging" |
| `ff2c2da` | 3b: read a run's logs in one Cloud Logging page (page_size=500; the API's default page of 50 needed several round trips) | `backend/logs.py` | `page_size=MAX_ENTRIES` | Measured fix (~7–9 s → ~4–5 s), kept apart from features |
| `b25bdfb` | 3b: Log Viewer filters - task, minimum severity, message search (in the browser, no extra Cloud Logging calls) | `frontend/src/sections/LogViewer.jsx`, `frontend/src/sections/LogToolbar.jsx` | `filterEntries`, `severityRank`, `uniqueTaskNames`; toolbar | PRD "Filter logs by task", "Search log messages", "Filter by severity" |
| `21061c7` | 3b: Log Viewer JSON payload dialog - click a row to see the entry's structured JSON payload and a readable stack trace | `frontend/src/sections/LogViewer.jsx`, `frontend/src/sections/LogTable.jsx`, `frontend/src/sections/LogPayloadDialog.jsx` | Clickable rows; `selectedEntry`; dialog | PRD "View structured JSON payload" |

**Files created or changed.** New: `backend/logs.py`, `backend/tests/test_logs.py`,
`backend/tests/test_logs_api.py`, `frontend/src/sections/RunPicker.jsx`, `LogTable.jsx`,
`LogToolbar.jsx`, `LogPayloadDialog.jsx`. Changed: `backend/main.py` (router),
`backend/mock_data.json` (`logs`, `_logs_note`), `frontend/src/api.js` (`getRunLogs`),
`frontend/src/sections/CostAnalysis.jsx` (imports `RunPicker`), `LogViewer.jsx` (placeholder
replaced). Sizes now: `logs.py` 148, `test_logs.py` 143, `test_logs_api.py` 93,
`LogViewer.jsx` 164, `LogTable.jsx` 79, `LogPayloadDialog.jsx` 67, `LogToolbar.jsx` 66,
`RunPicker.jsx` 27, `CostAnalysis.jsx` 108 (was 131).

**Data flow (one run).** Log Viewer opens → `getPipelines()` → newest run →
`loadLogs(jobId)` (clears old logs, resets Task to "All") → `getRunLogs(jobId)` →
`GET /api/logs/{job_id}` → `get_run_logs` → `pipelines.get_pipeline_details(job_id)` (1c: mock
mode, 404, 502) → `task_names_by_job(tasks)` (`{custom_job_id: task_name}`, steps that never
ran skipped) → `run_log_filter(job_id, custom_job_ids)` → `api_log_filter(run_filter,
create_time)` → `load_raw_entries` (mock: `mock_data.json` `logs[job_id]`; real:
`read_log_entries` → `list_entries(..., DESCENDING, max_results=500, page_size=500)` →
`to_api_repr()`; any error → 502 "Could not load logs from Cloud Logging: …") →
`entry_to_dict` for each (severity or "DEFAULT"; task name from the `job_id` label, else "Run
level"; `entry_message`) → `entries.reverse()` → JSON → `logs` state → on every render
`filterEntries(entries, task, minSeverity, searchText)` → `LogToolbar` + "Showing X of Y
entries" + `LogTable` → row click → `selectedEntry` → `LogPayloadDialog`.

Filters built for the real run (custom job IDs replaced):
```
(resource.type="aiplatform.googleapis.com/PipelineJob" AND resource.labels.pipeline_job_id="sample-training-pipeline-20261031125538")
OR (resource.type="ml_job" AND (resource.labels.job_id="<LOAD_DATA_JOB>" OR resource.labels.job_id="<TRAIN_MODEL_JOB>"))
```
The API call prepends `timestamp>="<create_time>" AND (…)`; the Console link uses the filter
without it.

Response of `GET /api/logs/{job_id}` (mock FAILED run, abridged; `…` = shortened):
```json
{"job_id": "demo-training-pipeline-20261021170000",
 "logging_url": "https://console.cloud.google.com/logs/query;query=%28resource.type%3D…;timeRange=2026-10-21T11:30:00Z%2F<now + 1 s>?project=<PROJECT_ID>",
 "max_entries": 500,
 "entries": [
  {"insert_id": "…", "timestamp": "2026-10-21T11:30:03.500000Z", "severity": "INFO",
   "task_name": "Run level", "message": "Pipeline run: RUNNING",
   "payload": {"@type": "type.googleapis.com/google.cloud.aiplatform.logging.PipelineJobLogEntry",
               "pipelineName": "demo-training-pipeline", "state": "PIPELINE_STATE_RUNNING", …}},
  {"insert_id": "demo00000001", "timestamp": "2026-10-21T11:30:10.000000Z", "severity": "INFO",
   "task_name": "load-data", "message": "Waiting for job to be provisioned.", "payload": null},
  …
  {"insert_id": "demo00000009", "timestamp": "2026-10-21T11:33:10.200000Z", "severity": "ERROR",
   "task_name": "train-model", "message": "Training failed",
   "payload": {"message": "Training failed", "gcp": {…}, "pipeline": {"pipeline_run_id": "2222222222222222222", …},
               "component": {…}, "execution": {…}, "correlation": {…}, "metadata": {…},
               "levelname": "INFO", "stack_trace": "Traceback (most recent call last):\n  …\nValueError: Deliberate failure (fail_on_purpose=True) for the dashboard demo\n"}},
  …
  {"insert_id": "…", "timestamp": "2026-10-21T11:33:48.000000Z", "severity": "ERROR",
   "task_name": "Run level",
   "message": "Pipeline run: FAILED - The DAG failed because some tasks failed. The failed tasks are: [train-model].",
   "payload": {…, "state": "PIPELINE_STATE_FAILED", "error": {"code": 9, "message": " The DAG failed …"}}}
 ]}
```

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `run_log_filter` | `backend/logs.py` | Run-level group, plus `OR` the `ml_job` group when there are custom jobs; every group bracketed |
| `api_log_filter` | same | `timestamp>="<create_time>" AND (<run filter>)` |
| `task_names_by_job` | same | `{custom_job_id: task_name}` from 1c's tasks, skipping steps that never ran |
| `event_message` | same | One line for a Vertex state-change event (`"Train model: FAILED - …"`, `"Pipeline run: RUNNING"`), or None |
| `entry_message` | same | `textPayload`; else `jsonPayload.message` (kept even if ""); else the event line or the JSON text |
| `entry_to_dict` | same | Raw entry → `{insert_id, timestamp, severity, task_name, message, payload}` |
| `read_log_entries` | same | The one Cloud Logging call (newest 500, one page) |
| `load_raw_entries` | same | Mock or real raw entries, newest first |
| `get_run_logs` | same | `GET /api/logs/{job_id}`: details → filters → entries → reversed → response |
| `getRunLogs` | `frontend/src/api.js` | `GET /api/logs/<jobId>` |
| `loadLogs` | `sections/LogViewer.jsx` | Selects a run, clears old logs, resets Task, fetches |
| `filterEntries`, `severityRank`, `uniqueTaskNames` | same | Browser filters (task, minimum severity, search) and the Task options |
| `SeverityChip`, `LOG_COLUMNS`, `cellStyle` | `sections/LogTable.jsx` | Severity colours, columns, nowrap / pre-wrap cells |
| `LogPayloadDialog` | `sections/LogPayloadDialog.jsx` | JSON payload, stack trace or plain text of one entry |

**Tests & checks.** 12 unit tests L1–L12 (`test_logs.py`) and 7 mock-mode API tests A1–A7
(`test_logs_api.py`), each listed in [6.1](#61-test-inventory); 72 tests in total pass (fresh
output in [6.2](#62-real-outputs)). Lint clean and `vite build` OK after every frontend piece.
Real route checked with curl on the real run and an older run (6.2), the counts confirmed with
`gcloud` and in Logs Explorer through the viewer's own link ([6.4](#64-checks-i-ran-myself-cloud) items 14–15), the filter numbers checked in node
with the real `filterEntries` on the real entries, and every screen clicked through in the
browser; see [6.3](#63-checks-per-part), row 3b.

**What the real data showed** (run `sample-training-pipeline-20261031125538`, read with
`gcloud` on 1 Nov: 169 entries, the same count as the portal).
- Only 5 entries are SDK lines; 11 are run-level entries, 8 of them without a `message`
  (Vertex state-change events → `event_message`, e.g. "Train model: FAILED - …").
- Vertex's run-level events name tasks by display name ("Train model"), so they stay "Run level".
- The uncaught traceback arrives as **15 separate stderr ERROR lines**, while the SDK writes
  **one** ERROR entry with `stack_trace`. pip's warnings on stderr are ERROR too.
- A step's whole output shares one timestamp, so newest-first would show tracebacks upside down.
- `insertId` is not unique: 163 distinct of 169 (Vertex reuses it for one task's events).
- Teardown lines ("Job failed.") arrive about 3 minutes after the run's end time, which is why
  the API filter has no end time.
- Portal result (temporary uvicorn :8001, 1 Nov): 169 entries; INFO 138 / ERROR 29 / DEBUG 1 /
  WARNING 1; Run level 11 / load-data 63 / train-model 95; first "Pipeline run: RUNNING", last
  "Job failed.". Older run `sample-training-pipeline-20261028160441` (before the SDK): 119
  entries, INFO 91 / ERROR 28, all of them noise (pip stderr and the line-by-line traceback).

**Browser checks** (in the 3b chat, built-in browser, 1366×900, real mode): 169 rows oldest
first, 29 red + 1 orange severity chips; filters train-model → 95, train-model + Error → 21,
+ search "deliberate" → 2, "zzz" → "No log entries match"; switching run resets Task and keeps
the severity (older run: Error → 28 of 119); payload dialog for "Training failed" shows every
SDK group, `levelname` "INFO" against the ERROR title, `pipeline_run_id` = the billing ID, and
a readable stack trace; a text entry shows "Plain text entry (no JSON payload)"; a run-level
event shows Vertex's event JSON; Cost Analysis unchanged after the `RunPicker` move; no console
errors.

**Problems we hit & fixes.**
- The google-cloud-logging client adds "last 24 hours" to any filter without the word
  `timestamp` (`_add_defaults_to_filter` in `logging_v2/_helpers.py`), so older runs showed
  nothing → `api_log_filter` starts at the run's creation time (also keeps the search small).
- In the Logging query language `OR` binds tighter than `AND` (unlike SQL) → every group is
  bracketed (L1, L2).
- Most run-level entries have no `message` → `event_message` builds one from `state` and
  `error` (L10–L12); Vertex's error messages can start with a space → `.strip()`.
- The Logging API leaves `severity` out when it is DEFAULT → `"DEFAULT"` (L8).
- Blank stderr lines have `message` "" → kept as "" (L9), the table shows "(empty message)".
- `insertId` repeats → React row key `${insert_id}-${timestamp}`.
- Newest-first order reads tracebacks upside down → load newest, `reverse()`.
- ~8–9 s per load in the browser (vs ~1.1 s for the details route): the API's default page is
  50 entries, so 169 entries needed 4 round trips → `page_size=500` cut it to ~4–5 s
  (measured: 9.07 / 6.92 s before, 5.42 / 4.33 s after); the remaining ~2 s is Cloud Logging's
  own query time.
- `test_logs.py` reached 234 lines → API tests moved to `test_logs_api.py`.
- Snap `gcloud` cannot write with `> file` either (like `bq` in 2b) → `| cat > file`.

**Link to other parts.** Reuses 1c (`get_pipeline_details` with its mock mode / 404 / 502,
`logging_url`, `short_status`, the run-level and `ml_job` filters of its log links), 1b (filter
in the browser during render, inputs in a display-only toolbar, "Showing X of Y" wording), 2b
(`RunPicker` and the `loadCost` pattern, now shared; "Run level" wording) and 3a (SDK field
names in the payload dialog; level from `severity`, not `levelname`).

**Demo script.** Portal → Log Viewer → pick the FAILED run `sample-training-pipeline-20261031125538`:
169 rows oldest first. Minimum severity Error → 29; Task train-model → 21; click "Training
failed" → the JSON payload with every SDK group and the readable stack trace. Then pick the
older run `…20261028160441` with Error still selected → 28 of 119, none real. Lines to say:
"the SDK writes one ERROR entry with the whole stack trace; without it the same crash is 15
separate ERROR lines and pip warnings are ERROR too (28 'errors' on an old run, none real)";
"one Cloud Logging call per run, filters in the browser"; "severity, not levelname". Finish
with "Open in Cloud Logging". Terminal:
```bash
curl -s http://localhost:8000/api/logs/<JOB_ID> | .venv/bin/python -c "import json,sys,collections; d=json.load(sys.stdin); e=d['entries']; print(len(e), collections.Counter(x['severity'] for x in e))"
.venv/bin/pytest backend/tests/test_logs.py backend/tests/test_logs_api.py -q   # 19 passed
```

**Be ready to answer.**
- *How does the viewer find all logs of one run?* Two groups in one filter: the run's own entries (`aiplatform.googleapis.com/PipelineJob` with the job ID label) and each step's custom job entries (`ml_job` with the custom job IDs from the run's details), from the run's creation time on.
- *Why not filter in Cloud Logging every time the user types?* One call per run (~4–5 s) and filters in the browser make every filter instant and cost no extra calls; a run has a few hundred lines and the cap is 500.
- *Why filter on `severity` and not `levelname`?* Vertex adds `levelname` "INFO" to every stdout line, so the SDK's ERROR line says `levelname` "INFO"; the entry's top-level `severity` is the real level, and the filter is a minimum like Logs Explorer.
- *Why load the newest 500 but show them oldest first?* Newest first keeps the latest lines when a run has more than 500; oldest first reads like a log file, because a traceback's lines share one timestamp and would read upside down.
- *What does the SDK give you that plain prints don't?* On the same failure the SDK writes one ERROR entry with the whole stack trace and the run / task / trace fields; without it the traceback is 15 separate ERROR lines and pip warnings also show as ERROR (28 "errors" on the old run, none real).

### Part 4a: Model Registration (Method 1)
**Goal.** PRD Module 4 – Model Registration: "Provide a simple interface for registering machine
learning models into Vertex AI Model Registry." Method 1: "Upload serialized model artifacts.
Supported formats: Pickle (.pkl), Joblib (.joblib)." Model Metadata: "During registration,
capture: Model Name, Display Name, Description, Framework, Framework Version, Python Version,
Artifact Location, Labels, Tags, Owner, Version, Environment (Dev / QA / Prod)." Supported
Framework Flavors: "At minimum: Scikit-Learn, XGBoost, LightGBM, CatBoost, PyTorch, TensorFlow,
Custom." Registration Workflow: "1. Upload artifacts 2. Validate files 3. Upload artifacts to
Cloud Storage 4. Register model in Vertex AI Model Registry 5. Display registration status
6. Store model metadata." Method 2 (custom prediction script, requirements file, optional
container) is Part 4b.

**Approach we took.**
0. Piece 0 (Rohit, his terminal, free): checked that the prebuilt container `sklearn-cpu.1-5`
   exists in the asia registry, that the registry was empty, and copied 0c's sample model to
   the laptop as the test file (999 bytes).
1. `backend/model_files.py`: checks an uploaded file **without loading it**, using only the
   standard library (`pickletools`); 10 unit tests MF1–MF10. A follow-up commit added the
   INST-opcode assert to MF8.
2. `backend/model_metadata.py`: every metadata rule as a pure function (names, versions,
   labels, tags, serving container, GCS paths, form check, metadata record); 12 unit tests
   MM1–MM12.
3. `backend/models.py`: `POST /api/models` and `GET /api/models` with the Cloud Storage and
   Vertex AI calls, mock mode, `python-multipart`, 2 mock models; 8 mock-mode API tests
   MA1–MA8; one read-only real check on a temporary uvicorn (:8001): empty list, and a 400 for
   a renamed text file before any cloud call.
4. `ModelRegistry.jsx` section + display-only `ModelForm.jsx`, `RegistrationStatus.jsx`,
   `ModelTable.jsx`; `api.js` gets `readJson` + `postForm`.
5. Piece 5 (Rohit, in the portal + his terminal, free): real v1 registration of the sample
   model, the same version again (409), then v2, each checked with `gcloud`.

**Why this way, not another.**
| Choice | Used | Not used | Why |
|---|---|---|---|
| File check (D1) | Read the pickle's opcodes with `pickletools.genops` (standard library) and list every class it would import (`GLOBAL`, `INST`, `STACK_GLOBAL` with memo tracking); reject unsafe imports; check the chosen framework's library is inside. Checks in order: extension, size (empty / over 100 MB), pickle header `0x80` + protocol 2–5, unsafe imports, framework | `pickle.load` / `joblib.load` on the server; extension check only | Loading a pickle runs code from the file, so "The server never unpickles uploads; Vertex AI loads the model in its own serving container" (`model_files.py`). The header check makes compressed joblib files and renamed files (e.g. a CSV called `model.pkl`) fail with a clear message. joblib writes raw numpy bytes inside the file, so the scan stops there (`scan_complete` false, shown in the UI) |
| Which frameworks Method 1 registers (D2) | Scikit-Learn and XGBoost (prebuilt Vertex containers that load `.pkl` / `.joblib`); the other five get a 400 pointing to Method 2 | Accepting every framework and failing later at deploy time | LightGBM and CatBoost have no prebuilt container, PyTorch needs `.mar`, TensorFlow a SavedModel (`model_metadata.py`). The form still offers all 7 PRD frameworks; the backend says which ones need Method 2 |
| Serving container (D3) | `<us \| europe \| asia>-docker.pkg.dev/vertex-ai/prediction/<sklearn-cpu \| xgboost-cpu>.<major>-<minor>:latest`, from the Framework Version; the version lists come from Rohit's `gcloud artifacts docker images list asia-docker.pkg.dev/vertex-ai/prediction` on 1 Nov 2026 (sklearn 0.20–1.6, xgboost 0.82–2.1) | A free-text image field; one fixed image | The model must be served by the library version it was trained with; the sample (sklearn 1.5.2) → `sklearn-cpu.1-5` (its `latest` tag rebuilt 30 Jul 2026). The regional prefix only makes pulls faster ("Google copies the prebuilt images to these three registries") |
| Where each metadata field lives (D4) | Model Name → Vertex model ID; Display Name, Description → the same Vertex fields; Version → version alias (`v1`, `v2`…); Framework + Environment → labels `framework=` / `environment=` (+ `managed-by=mlops-portal`); user Labels → labels; Tags → labels with an empty value; Owner, Framework Version, Python Version → `version_description`; Artifact Location → `artifact_uri`. All 12 PRD fields + Vertex IDs + file check + time → `metadata.json` in GCS (PRD step 6) | Labels for everything; a database | "Vertex models have no tags field, and label values may be empty"; Owner (an email), versions (dots) contain characters labels don't allow, "so they are shown in the Console here and stored in full in metadata.json" (`model_metadata.py`). Label rules (Google Cloud): key 1–63 characters starting with a lowercase letter, value 0–63, only a–z 0–9 `_` `-` (ASCII), at most 64. Invalid labels are rejected with a message, never rewritten; `framework`, `environment`, `managed-by` are reserved |
| Versions (D4) | The same Model Name again → a new Vertex version of that model (`parent_model`), made the default | A new model per version | Vertex's own versioning: one model with versions `@1`, `@2`, and aliases `v1`, `v2` the user chose |
| GCS layout and overwrite (D5) | `gs://<BUCKET>/registered-models/<model-name>/<version>/artifacts/model.pkl` (or `model.joblib`) + `…/<version>/metadata.json`; upload with `if_generation_match=0` | Keeping the uploaded file name; checking "does it exist?" first | "Prebuilt containers look for exactly model.pkl / model.joblib in artifact_uri, so the upload is renamed; metadata.json sits outside the serving folder". `if_generation_match=0` = "only if no file exists yet": Google refuses the upload (409), so a registered version can never be overwritten, with no race between check and write |
| Failure halfway (D5) | Vertex fails → delete the file just uploaded, then 502; metadata write fails → 502 that names the registered model | Leaving the file behind | Without the clean-up the same version could never be retried (the upload would get 409) |
| Registration status (D6) | POST returns the five workflow steps (`DONE` / `SKIPPED (mock mode)`); every error names its step ("Validate files: …", "Upload to Cloud Storage: …", "Register in Vertex AI Model Registry failed: …", "Store model metadata failed …") | A job ID plus polling | Registration takes about a minute and runs inside the request (`sync=True`, a plain `def` route runs in a thread); PRD step 5 is this list shown in the UI |
| Model list (D6) | `GET /api/models`: `Model.list(order_by="create_time desc")`, one row per model = its default (newest) version | Listing every version | "One row per model, showing its default (newest) version; all versions are in the Console" (`models.py`) |
| Three backend files (D7) | `model_files.py` (file check, standard library only), `model_metadata.py` (metadata rules, pure), `models.py` (routes + Google calls) | One `models.py` | Exception to "one PRD module = one backend file" agreed in the 4a chat: each file can be tested and explained on its own. `models.py` 235 and `model_metadata.py` 203 lines accepted (keyword arguments one per line / constants and comments), like `pipelines.py` 222 (after 4b: `models.py` 230, `model_metadata.py` 226, see Part 4b D6) |
| Upload format (D8) | `multipart/form-data` (`FormData` in the browser, `File` / `Form` in FastAPI) with `python-multipart` | JSON with the file as base64 | The browser sends files this way natively; FastAPI needs `python-multipart` to read `File` / `Form` |
| Google clients | Created inside the functions; every `aiplatform` call gets `project=` and `location=` | Clients at import; relying on `pipelines.py`'s `aiplatform.init` | Mock mode and the tests need no credentials; no hidden dependency on another module's import |

Decisions D1–D8 were agreed in the 4a chat on 1 Nov.

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `afb450f` | 4a: model file validation without unpickling (pickletools scan, unsafe imports, framework check) + tests | `backend/model_files.py`, `backend/tests/test_model_files.py` | `file_type_of`, `check_size`, `check_pickle_header`, `imported_names`, `check_unsafe`, `check_framework`, `validate_model_file`; MF1–MF10 | The security core, tested on tiny hand-made pickles before any route exists |
| `b75b83f` | 4a: test that the INST opcode is scanned like GLOBAL | `backend/tests/test_model_files.py` | INST assert in MF8 (`b"\x80\x02(ios\nsystem\n."` → `["os.system"]`, rejected) | `INST` handling was added beyond the piece-1 prompt; this proves it |
| `fdaf314` | 4a: model metadata rules - name/version checks, label and tag rules, prebuilt serving container per framework, GCS paths, form check, metadata record + tests | `backend/model_metadata.py`, `backend/tests/test_model_metadata.py` | 13 pure functions; MM1–MM12 | Every rule fixed and tested before the Google calls |
| `4442488` | 4a: model registration routes - POST /api/models (validate, upload to GCS without overwrite, register in Vertex AI with versions, store metadata.json) + GET /api/models, mock mode, API tests | `backend/models.py`, `backend/main.py`, `backend/requirements.txt`, `backend/mock_data.json`, `backend/tests/test_models_api.py` | Routes + Cloud Storage / Vertex calls; router; `python-multipart`; `models` + `_models_note`; MA1–MA8 | The API works in mock mode and reads the real registry (curl on :8001) before any UI |
| `f8b989a` | 4a: Model Registry section - registration form (file + all PRD metadata), registration status with steps and stored metadata, registered models table | `frontend/src/api.js`, `frontend/src/sections/ModelRegistry.jsx`, `ModelForm.jsx`, `RegistrationStatus.jsx`, `ModelTable.jsx` | Placeholder replaced; 3 display-only files; `readJson`, `postForm`, `getModels`, `registerModel` | PRD Method 1 UI, workflow step 5 |

**Files created or changed.** New: `backend/model_files.py`, `backend/model_metadata.py`,
`backend/models.py`, `backend/tests/test_model_files.py`, `test_model_metadata.py`,
`test_models_api.py`, `frontend/src/sections/ModelForm.jsx`, `RegistrationStatus.jsx`,
`ModelTable.jsx`. Changed: `backend/main.py` (router), `backend/requirements.txt`
(`python-multipart`), `backend/mock_data.json` (`models`, `_models_note`), `frontend/src/api.js`
(`readJson`, `postForm`, `getModels`, `registerModel`; `getJson` behaves the same),
`ModelRegistry.jsx` (placeholder replaced). Sizes now: `model_files.py` 135, `model_metadata.py`
203, `models.py` 235, `test_model_files.py` 93, `test_model_metadata.py` 153,
`test_models_api.py` 95, `ModelRegistry.jsx` 127, `ModelForm.jsx` 118, `RegistrationStatus.jsx`
117, `ModelTable.jsx` 56, `api.js` 72. (Part 4b changed several of these; current sizes are in the
Part 4b section.)

**Data flow (register one model).** Model Registry form → "Register model" →
`handleSubmit` builds a `FormData` (`file` + the 11 form fields; since 4b `sendRegistration` builds
it) → `registerModel(formData)` →
`postForm('/api/models', …)` (no Content-Type header: the browser sets the multipart boundary) →
`POST /api/models` → `register_model` (since 4b the 11 fields come from `metadata_form` via
`Depends`) → `file.file.read()` → `prepare_registration` (`check_form`;
`validate_model_file`: extension, size, header, `imported_names`, `check_unsafe`,
`check_framework`; `build_labels(parse_labels, parse_tags, …)`; `serving_image`; `model_paths`;
`version_description`; any `ValueError` → 400 "Validate files: …") → mock: `mock_registration`
(409 if the mock list has that version; else steps DONE, DONE, SKIPPED ×3, nothing written) /
real: `real_registration` → (since 4b first `version_folder_used` → 409) → `upload_model_file` (`blob.upload_from_string(…,
if_generation_match=0)`; `PreconditionFailed` → 409) → `register_in_vertex`
(`find_parent_model` → `aiplatform.Model.upload(…, parent_model=…, is_default_version=True,
sync=True)`; failure → `blob.delete()` + 502) → `registration_record` (`build_metadata` + where
and when) → `write_metadata` (`metadata.json`; failure → 502 naming the registered model) →
`{status, steps, metadata}` → `RegistrationStatus` (success alert, step chips, metadata table)
→ `loadModels()`.

**Data flow (list).** Section opens → `loadModels()` → `getModels()` → `GET /api/models` →
`list_models` → mock: `mock_data.json` → `models`; real: `aiplatform.Model.list(order_by="create_time
desc", project=…, location=…)` → `model_to_dict` each (since `59872e7` in `model_metadata.py`, given
`model.to_dict()`; `split_labels`: empty-value labels → tags;
`framework` / `environment` read from the labels; the three portal labels hidden from Labels)
→ `ModelTable`. Any error → 502 "Could not list models from Vertex AI Model Registry: …".

Response of `POST /api/models` in mock mode (owner and bucket replaced):
```json
{"status": "REGISTERED",
 "steps": [{"name": "Upload artifacts", "status": "DONE"},
           {"name": "Validate files", "status": "DONE"},
           {"name": "Upload to Cloud Storage", "status": "SKIPPED (mock mode)"},
           {"name": "Register in Vertex AI Model Registry", "status": "SKIPPED (mock mode)"},
           {"name": "Store model metadata", "status": "SKIPPED (mock mode)"}],
 "metadata": {"model_name": "iris-classifier", "display_name": "Iris classifier",
   "description": "Sample LogisticRegression on iris", "framework": "Scikit-Learn",
   "framework_version": "1.5.2", "python_version": "3.11", "owner": "<OWNER_EMAIL>",
   "version": "v2", "environment": "Dev", "labels": {"team": "fraud"}, "tags": ["baseline"],
   "artifact_location": "gs://<BUCKET>/registered-models/iris-classifier/v2/artifacts",
   "serving_image": "asia-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-5:latest",
   "original_filename": "my_model.pkl",
   "file_check": {"file_type": "pickle", "size_bytes": 58, "modules": ["sklearn"], "scan_complete": true},
   "vertex_model": "projects/demo-project/locations/us-central1/models/iris-classifier",
   "vertex_version_id": "mock", "registered_at": "2026-11-01T16:11:51.547911Z"}}
```
In real mode the last two are `projects/<PROJECT_NUMBER>/locations/asia-south1/models/iris-classifier`
and `"1"` (or `"2"`), and the same record is stored as `metadata.json`.

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `file_type_of`, `check_size`, `check_pickle_header` | `backend/model_files.py` | Extension → `pickle` / `joblib`; empty / over 100 MB; `0x80` + protocol 2–5 |
| `imported_names` | same | Walks `pickletools.genops`, returns every `module.name` the file would import (`GLOBAL`, `INST`, `STACK_GLOBAL` from the last two strings pushed, with `MEMOIZE` / `PUT` / `GET` tracking) and whether the whole file was read |
| `check_unsafe`, `check_framework` | same | First unsafe import (`os`, `subprocess`, `sys`, `socket`, `builtins.eval` / `exec` / `getattr` / `open`, …) → error; no class of the chosen framework → error |
| `validate_model_file` | same | Runs all checks → `{file_type, size_bytes, modules, scan_complete}` |
| `check_model_name`, `check_version`, `check_number_version` | `backend/model_metadata.py` | Regex rules for Model Name, Version, Framework / Python Version |
| `parse_labels`, `parse_tags` | same | `"team=fraud, stage=test"` → dict; `"baseline, iris"` → list; errors name the bad item |
| `build_labels`, `split_labels` | same | Form → Vertex labels (tags as empty values, portal labels, reserved names, max 64); Vertex labels → (labels, tags) for the list |
| `registry_prefix`, `serving_image` | same | Region → `us` / `europe` / `asia`; framework + version → prebuilt container URI, or a "Method 2" / "supported: …" error |
| `model_paths`, `version_description` | same | GCS `artifact_uri`, model blob, metadata blob; the Owner / versions text |
| `check_form`, `build_metadata` | same | Field checks in order; the full record for `metadata.json` and the response |
| `prepare_registration` | `backend/models.py` | Every check and every value to register, before any cloud call |
| `mock_registration`, `real_registration` | same | Mock: checks only, 409 for an existing mock version; real: upload → register → metadata, with the step-named errors and clean-up |
| `upload_model_file`, `find_parent_model`, `register_in_vertex`, `write_metadata` | same | The four Google calls (GCS upload without overwrite, does the model exist, `Model.upload`, `metadata.json`) |
| `model_to_dict`, `list_models`, `register_model` | same (`model_to_dict` moved to `model_metadata.py` in `59872e7`) | Vertex model → row; `GET /api/models`; `POST /api/models` |
| `readJson`, `postForm`, `getModels`, `registerModel` | `frontend/src/api.js` | Shared error handling (FastAPI `detail`); multipart POST; the two Module 4 calls |
| `loadModels`, `handleRefresh`, `updateField`, `handleSubmit` | `sections/ModelRegistry.jsx` | List loading, form state, registration (form values kept for the next version) |
| `FIELDS`, `SelectField` | `sections/ModelForm.jsx` | The text fields with helper texts; Framework / Environment selects; file picker |
| `StepList`, `MetadataTable`, `METADATA_ROWS` | `sections/RegistrationStatus.jsx` | Step chips; the stored metadata, one row per field |
| `MODEL_COLUMNS`, `versionText` | `sections/ModelTable.jsx` | Registered models table; "v2, default (#2)" |

**Tests & checks.** 10 unit tests MF1–MF10 (`test_model_files.py`), 12 unit tests MM1–MM12
(`test_model_metadata.py`) and 8 mock-mode API tests MA1–MA8 (`test_models_api.py`), each listed
in [6.1](#61-test-inventory); 102 tests in total pass (fresh output in [6.2](#62-real-outputs)).
Lint clean and `vite build` OK. Nothing is unpickled in any test. Real route checked with curl on
:8001 (empty registry, 400 before any cloud call), the real registrations checked with `gcloud`
([6.4](#64-checks-i-ran-myself-cloud) items 16–19); see [6.3](#63-checks-per-part), row 4a.

**What the real registration showed** (company project, 1 Nov, Rohit in the portal + `gcloud`).
- v1 of the sample model (`iris-classifier`, Scikit-Learn 1.5.2, Python 3.11, Dev, label
  `team=dataops`, tag `baseline`): 5 steps DONE, Vertex version 1, File Check "pickle, 999 bytes,
  modules: numpy, sklearn", scan complete. Vertex shows the labels `baseline: ''`,
  `environment: dev`, `framework: scikit-learn`, `managed-by: mlops-portal`, `team: dataops`, the
  image `sklearn-cpu.1-5:latest` and the `versionDescription` "Owner: <OWNER_EMAIL> | Framework:
  Scikit-Learn 1.5.2 | Python 3.11 | Environment: Dev". GCS has `model.pkl` (999 bytes) and
  `metadata.json` (952 bytes) with all 12 PRD fields.
- v1 again → 409 from Google's precondition; nothing changed in GCS.
- v2 → Vertex version 2, now the default; v1 keeps only its `v1` alias.
- Vertex adds its own `default` alias to the default version, so the table shows
  "v1, default (#1)", later "v2, default (#2)".
- The model's resource name uses the project **number**, not the ID.

**Browser checks** (mock mode, built-in browser, 1366×900, 1 Nov): the table shows the 2 mock
models; v2 registers with 2 DONE + 3 SKIPPED steps and every metadata row; v1 → the 409 message;
a renamed CSV, an `os.system` pickle, label `Team=x` and LightGBM → their 400 messages; no
JavaScript console errors.

**Problems we hit & fixes.**
- Rohit's `:8000` uvicorn (with `--reload`) stopped answering during piece 3: a reload ran after
  `models.py` appeared but before `python-multipart` was installed, and FastAPI refuses `File` /
  `Form` routes without it, so the worker died and the reloader waited for the next change.
  `touch backend/main.py` started a new worker.
- Compressed joblib files can't be scanned (zlib bytes) → the header check rejects them with
  "save with joblib.dump(model, path) without compress".
- joblib files embed raw numpy bytes that `genops` can't read → stop there and report
  `scan_complete` false (MF7), shown as an info alert in the UI.
- A pickle can import with `INST` (a protocol 0 opcode still accepted in a protocol 2 file) →
  `imported_names` treats it like `GLOBAL` (MF8, `b75b83f`).
- Owner and versions contain `@` and dots, which labels don't allow → `version_description` and
  `metadata.json` instead of labels.
- In mock mode the Artifact Location shows the bucket from `config.yaml` (only the cloud calls
  are skipped).
- `models.py` reached 235 lines (keyword arguments one per line in `Model.upload` and the
  12-parameter route) → accepted (D7). (In 4b the form fields moved into `metadata_form` and
  `model_to_dict` into `model_metadata.py`; `models.py` is now 230.)

**Cost.** Registration is free (Model Registry has no charge); 2 tiny files per version in GCS;
no endpoint deployed.

**Link to other parts.** Uses 0c (the sample `model.pkl` from `save_model`, scikit-learn 1.5.2),
0a (the bucket, ADC) and 1a (`pipelines.last_part` for the model ID, until `59872e7` moved
`model_to_dict` into `model_metadata.py`). Reuses 1a/1b patterns
(Refresh button, columns array, `formatTime`, `formatLabels`) and 3b's route patterns (client
created inside functions, mock check first, 502 with Google's message, temporary uvicorn :8001
for the real check). Feeds Part 5: registered models with a prebuilt container are what gets
deployed.

**Demo script.** Portal → Model Registry. Fill the form for `iris-classifier`, Framework
Scikit-Learn 1.5.2, Python 3.11, Version `v3` (v1 and v2 exist), choose `~/sample-model.pkl`,
"Register model" → about a minute → 5 DONE chips, Vertex version 3, File Check "pickle, 999
bytes, modules: numpy, sklearn" and the metadata table. Then submit the same version again →
409. Then pick a CSV renamed to `.pkl` → "Validate files: This is not a pickle…". Lines to say:
"the server never unpickles an upload; it reads the opcodes with pickletools"; "a registered
version can't be overwritten: Google checks it"; "tags are labels with an empty value". Terminal:
```bash
curl -s http://localhost:8000/api/models | .venv/bin/python -m json.tool
gcloud ai models list-version iris-classifier --region=asia-south1      # Rohit runs gcloud
.venv/bin/pytest backend/tests/test_model_files.py backend/tests/test_model_metadata.py backend/tests/test_models_api.py -q   # 30 passed
```

**Be ready to answer.**
- *How do you check an untrusted pickle without loading it, and how complete is that?* I read the file's opcodes with `pickletools` and list every class it would import; anything like `os.system` or `builtins.eval` is rejected, and the chosen framework's classes must be inside. It isn't complete: a hand-crafted file can still fool a scanner that doesn't simulate the whole pickle stack, and joblib's numpy part isn't scanned. The real protection is that my server never loads the file; Vertex loads it in its own isolated serving container, and only IAM-authenticated users can upload.
- *Why only Scikit-Learn and XGBoost in Method 1, and which container?* Only those two have prebuilt Vertex containers that load a `.pkl` / `.joblib`; I pick `sklearn-cpu` or `xgboost-cpu` with the major.minor of the Framework Version, e.g. 1.5.2 → `sklearn-cpu.1-5`. LightGBM and CatBoost have no prebuilt container, PyTorch needs `.mar` and TensorFlow a SavedModel, so they go to Method 2.
- *Where does each metadata field live, and why are tags empty-value labels?* Name is the model ID, Version is a version alias, Framework and Environment are labels, Owner and the two versions go in the version description because labels can't hold `@` or dots, and all 12 fields are stored in `metadata.json` next to the artifacts. Vertex models have no tags field, but a label value may be empty, so a tag is a label with no value.
- *How do versions work, and why can't a version be overwritten?* The same Model Name again becomes a new Vertex version through `parent_model`, and the newest is the default. The file is uploaded with `if_generation_match=0`, so Google refuses it if that version's file already exists; I return 409, and there's no race between checking and writing.
- *What happens when a step fails halfway?* Each error names its step. If Vertex registration fails I delete the file I just uploaded so the version can be retried; if only `metadata.json` fails, the message says the model is registered and gives its resource name.

### Part 4b: Model Registration (Method 2)
**Goal.** PRD Module 4, Method 2: "Provide: Custom prediction script, Requirements file,
Optional custom container image. The system should package the artifacts and register the model
as a **Vertex AI Custom Model**." The same Model Metadata (12 fields), Supported Framework Flavors
and Registration Workflow (steps 1–6) as Method 1 apply (quoted in Part 4a). Method 1 has to keep
working exactly as before.

**Approach we took.**
0. Piece 0 (Rohit, his terminal): created the service account `mlops-build-sa` with three
   rights (bucket read, repo push, log write; the owner granted the log right), and built and ran
   the sample image locally with Docker (free) before any cloud build.
1. `backend/custom_model_files.py`: checks `predictor.py` (parsed with `ast`, never imported or
   run), `requirements.txt` (exact `==` pins only), the framework pin, the model artifact and the
   container image URI; 10 unit tests CF1–CF10 (`b417330`).
2. `serving/server.py` (the prediction server copied into every built image),
   `backend/custom_image.py` (Python version, Dockerfile, build context, image name, GCS paths) and
   the LightGBM iris sample in `examples/custom_model/`; 5 unit tests CI1–CI5 (`9a1cc44`).
3. Shared pieces in `models.py` / `model_metadata.py` so both methods use the same code: the
   metadata form through `Depends`, a version-folder guard, custom container routes in
   `register_in_vertex`, `registration_method`; `google-cloud-build`; `build_service_account` in
   `config.example.yaml` and `setup.sh` (`59872e7`).
4. `backend/custom_models.py`: `POST /api/models/custom` with mock mode and 9 mock-mode API tests
   CA1–CA9 (`b69cff8`); the Cloud Build call then moved into `custom_image.py` (`b1f66fb`). One
   real-mode check on a temporary uvicorn (:8001) with an invalid predictor: 400 before any cloud
   call.
5. UI: a Method 1 / Method 2 switch in the Model Registry section, the new display-only
   `CustomModelFiles.jsx`, and new status rows (`8389536`).
6. Real checks (Rohit, portal + `gcloud`, 2–3 Nov): unpinned requirements (400), v1 with a
   Cloud Build image, v2 with his own image, v1 again (409). The first v1 tries found a Cloud Build
   wait bug, fixed in `7807fd4` (poll the build, not the regional operation) with 3 fake-client
   tests CB1–CB3.
7. These notes; Rohit deleted the untagged images left by the failed tries.

**Why this way, not another.**
| Choice | Used | Not used | Why |
|---|---|---|---|
| How the image is made (D1) | When no image is given, the portal uploads a build context (`Dockerfile`, `predictor.py`, `requirements.txt`, `server.py`) to GCS and **Cloud Build** builds and pushes `<REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/<model>:<version>` | Vertex AI Custom Prediction Routines (CPR) or a local `docker build` | CPR and local Docker need a Docker daemon on the portal machine, `docker login` through gcloud and a large push from the laptop, and don't work when the portal runs on Cloud Run. Cost: $0.006 per build-minute on the default `e2-standard-2` pool, 2,500 free build-minutes per month per billing account (shared with the other interns); a build takes ~1 min → ~$0.006. Artifact Registry: 0.5 GB/month free per billing account, then ~$0.10/GB-month; the sample image is ~567 MB unpacked locally |
| Who the build runs as (D2) | Its own service account `mlops-build-sa`: `storage.objectViewer` on the bucket and `artifactregistry.writer` on `mlops-repo` (resource level, granted by Rohit), `logging.logWriter` on the project (granted by the owner) | The default Cloud Build account; the Compute Engine default account | A build runs `pip install` on the user's requirements, and installing a package can run its code, so the build gets least privilege (`setup.sh` section 6). The legacy Cloud Build account's rights were not checked, and the Compute default account has Editor. Fallback if the new account is blocked: point `build_service_account` at `mlops-pipeline-sa` and give it repo writer (config only, no code change) |
| Checking the user's files (D3) | `predictor.py` parsed with `ast` only; contract: top-level `load(artifacts_dir)` and `predict(model, instances)`. `requirements.txt`: `package==version` lines only (no options, URLs or paths). The framework's package must be pinned at exactly the Framework Version. A model artifact file is required; `.pkl` / `.joblib` artifacts get 4a's opcode scan | Importing or running the predictor to test it; free-form requirements | "predictor.py is only parsed with ast, never imported or run: it runs later inside the serving container on Vertex AI, not on this server" (`custom_model_files.py`). "Exact pins give the same versions at every build", and "packages must come from PyPI, so the build can't download code from anywhere else" (code comments) |
| Serving contract (D4) | Built and own images both answer `POST /predict` and `GET /health` on port **8080** (Vertex's `AIP_*` variables). `serving/server.py` uses the standard library + `google-cloud-storage`, downloads `AIP_STORAGE_URI` and loads the model once. Dockerfile: `mirror.gcr.io/library/python:<3.x>-slim`, `libgomp1`, a non-root user. An own image is checked by format only | A web framework in the image; checking the user's image by pulling it | "Vertex AI only gives the gs:// path; the container must fetch the files itself" and "Load once at start-up, so a running server always has a loaded model" (`server.py`). `mirror.gcr.io` "avoids Docker Hub pull limits on shared build machines"; "LightGBM's wheel needs the OpenMP runtime (libgomp1)" (`custom_image.py`). Vertex pulls an image only at deploy time (Part 5), so a wrong image shows up there |
| GCS layout and overwrite (D5) | `registered-models/<model>/<version>/` with `artifacts/<file>`, `source/predictor.py`, `source/requirements.txt`, `source/build-context.tar.gz` (only when the portal builds) and `metadata.json`. Before uploading, `version_folder_used` lists the folder (both methods); every upload uses `if_generation_match=0`; a failed later step deletes the files this request uploaded | Only `if_generation_match=0` as in 4a | Method 1 and Method 2 put different files in the same version folder, "so if_generation_match alone can't stop one method from reusing a version the other registered" (`models.py`). Source files are kept apart "so the serving container doesn't download them" (`custom_image.py`); the clean-up is there "so the same version can be tried again" |
| Code placement (D6) | Method 2 mirrors Method 1's three files: `custom_model_files.py` (checks), `custom_image.py` (image recipe + the Cloud Build call), `custom_models.py` (route and steps); shared code stays in `models.py` / `model_metadata.py` | One big `custom_models.py` | Each file can be tested and explained on its own, like D7 of 4a. Accepted sizes: `custom_models.py` 217, `model_metadata.py` 226, `models.py` 230 |
| UI (D7) | One Model Registry section with a Method 1 / Method 2 switch; the metadata fields are shared and stay when switching; Method 2's status has 6 steps incl. "Build container image" (`DONE` / `SKIPPED (own image)` / `SKIPPED (mock mode)`); progress text: the build path shows the ~5-minute Cloud Build hint, otherwise 4a's wording | A second section; a separate Method 2 form | One place to register a model; Method 1 looks exactly as before |
| Waiting for the build (D8) | Poll `get_build` on the build's regional name every 10 s (`7807fd4`) | `operation.result()` on the long-running operation | Polling the regional operation returned 404 although the build succeeded (seen live on 2 Nov); reading the build by its regional name works and is the call `gcloud builds describe` uses |

Decisions D1–D8 were agreed in the 4b chat on 2 Nov.

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `b417330` | 4b: Method 2 file checks - predictor.py parsed with ast (never run), exact-pinned requirements, framework pin, artifact file, Artifact Registry image URI + tests | `backend/custom_model_files.py`, `backend/tests/test_custom_model_files.py` | `check_predictor`, `parse_requirements`, `requirement_texts`, `check_framework_pin`, `check_artifact`, `check_image_uri` and helpers; CF1–CF10 | The security core of Method 2, tested before any route or cloud call |
| `9a1cc44` | 4b: prediction server for custom images (Vertex container rules), image packaging helpers (Dockerfile, build context, image name, GCS paths), LightGBM iris sample + tests | `serving/server.py`, `backend/custom_image.py`, `backend/tests/test_custom_image.py`, `examples/custom_model/make_model.py`, `model.txt`, `predictor.py`, `requirements.txt` | The image recipe and the sample; CI1–CI5 | The image could be built and run locally with Docker (free) before Cloud Build |
| `59872e7` | 4b: shared registration pieces for Method 2 - metadata form via Depends, version-folder guard for both methods, custom container routes in register_in_vertex, registration_method, google-cloud-build, build service account in config and setup.sh, model_to_dict moved to model_metadata.py (pure, takes the model's dict) | `backend/models.py`, `backend/model_metadata.py`, `backend/requirements.txt`, `backend/tests/test_models_api.py`, `config.example.yaml`, `setup.sh` | `metadata_form`, `version_prefix`, `version_folder_used`, `plan.get("predict_route" …)`; `model_to_dict` moved (no more `pipelines` import); MA2 asserts `registration_method` | Method 1 changed first, with its tests still passing, so Method 2 could reuse it |
| `b69cff8` | 4b: Method 2 route - POST /api/models/custom validates the predictor/requirements/artifact, uploads to GCS without overwrite, builds the image with Cloud Build as mlops-build-sa (or uses the user's image), registers a custom container model, stores metadata.json; mock mode + API tests | `backend/custom_models.py`, `backend/main.py`, `backend/mock_data.json`, `backend/tests/test_models_api.py`, `backend/tests/test_custom_models_api.py` | Route + steps; router; third mock model `lgbm-iris`; MA1 expects 3 names; CA1–CA9 | The API works in mock mode, and real mode stops at validation, before any UI |
| `b1f66fb` | 4b: move the Cloud Build call into custom_image.py (image recipe and build together; custom_models.py keeps the route and steps) | `backend/custom_image.py`, `backend/custom_models.py` | `build_image(project_id, region, bucket, context_blob, image, service_account)`; `custom_models.py` 244 → 217 lines | ~200-line rule; `custom_image.py` stays free of `settings` |
| `8389536` | 4b: Model Registry Method 2 UI - method switch, predictor/requirements/artifact pickers + optional container image, status rows for image source, build log, serving routes, predictor check and requirements | `frontend/src/api.js`, `sections/ModelRegistry.jsx`, `ModelForm.jsx`, `CustomModelFiles.jsx`, `RegistrationStatus.jsx` | `registerCustomModel`; method state and switch; `ModelFileInput`; the three file pickers + image field; rows hidden when a method doesn't have them | PRD Method 2 UI, workflow step 5 |
| `7807fd4` | 4b: wait for Cloud Build by reading the build (get_build every 10 s) instead of the regional operation, which returned 404 although the build succeeded; tests with a fake client | `backend/custom_image.py`, `backend/tests/test_custom_image_build.py` | `POLL_SECONDS`, `RUNNING_STATES`, `wait_for_build`; CB1–CB3 | Bug found in the first real v1 tries (problems below) |

**Files created or changed.** New: `serving/server.py`, `examples/custom_model/make_model.py`,
`model.txt`, `predictor.py`, `requirements.txt`, `backend/custom_model_files.py`,
`backend/custom_image.py`, `backend/custom_models.py`, `backend/tests/test_custom_model_files.py`,
`test_custom_image.py`, `test_custom_image_build.py`, `test_custom_models_api.py`,
`frontend/src/sections/CustomModelFiles.jsx`. Changed: `backend/models.py`, `model_metadata.py`,
`main.py` (router), `mock_data.json` (`lgbm-iris`), `requirements.txt` (`google-cloud-build`),
`backend/tests/test_models_api.py` (MA1, MA2), `config.example.yaml` (`build_service_account`),
`setup.sh` (section 6), `frontend/src/api.js`, `ModelRegistry.jsx`, `ModelForm.jsx`,
`RegistrationStatus.jsx`. Sizes now: `custom_model_files.py` 188, `custom_image.py` 149,
`custom_models.py` 217, `models.py` 230, `model_metadata.py` 226, `serving/server.py` 113,
`test_custom_model_files.py` 127, `test_custom_image.py` 55, `test_custom_image_build.py` 76,
`test_custom_models_api.py` 118, `ModelRegistry.jsx` 187, `ModelForm.jsx` 153,
`CustomModelFiles.jsx` 67, `RegistrationStatus.jsx` 157, `api.js` 77. Sample:
`predictor.py` 736 bytes, `requirements.txt` `lightgbm==4.6.0` + `numpy==1.26.4`, `model.txt`
48,463 bytes (made by `make_model.py`: fixed seed and one thread, so every run gives the same
model).

**Data flow (register with a custom predictor).** Model Registry → switch to "Method 2: custom
predictor" → choose `predictor.py`, `requirements.txt`, the model artifact, optionally a container
image → "Register model" → `sendRegistration` builds a `FormData` (11 form fields +
`predictor_file`, `requirements_file`, `artifact_file`, `container_image`) →
`registerCustomModel(formData)` → `postForm('/api/models/custom', …)` → `register_custom_model`
(the 11 fields come from `models.metadata_form` through `Depends`) → `prepare_custom_registration`
(`check_form`; `check_predictor`; `parse_requirements`; `check_framework_pin`; `check_artifact`;
`choose_image`: own image → `check_image_uri`, else `build_python_version` + `image_uri`;
`build_labels`; `custom_paths`; `version_description`; any `ValueError` → 400 "Validate files: …")
→ mock: `mock_custom_registration` (409 if the mock list has that version; else steps DONE, DONE,
SKIPPED × 4 or SKIPPED (own image) at step 4, nothing written) / real:
`real_custom_registration` → `upload_step` (`version_folder_used` → 409; `upload_sources`: artifact,
`predictor.py`, `requirements.txt`, and `build-context.tar.gz` from `build_context` when the portal
builds, each with `if_generation_match=0`; `PreconditionFailed` → clean-up + 409; other errors →
clean-up + 502) → `custom_image.build_image` unless an own image (Cloud Build as
`mlops-build-sa`; `wait_for_build` every 10 s; not SUCCESS → clean-up + 502 with the build log
link) → `models.register_in_vertex` (same call as Method 1 plus `/predict`, `/health`, port 8080;
failure → clean-up + 502) → `custom_record` → `models.write_metadata` (`metadata.json`; failure →
502 naming the registered model) → `{status, steps, metadata}` → `RegistrationStatus` → `loadModels()`.

Response of `POST /api/models/custom` in mock mode (test settings: bucket `demo-bucket`, region
`us-central1`, project `demo-project`; owner replaced):
```json
{"status": "REGISTERED",
 "steps": [{"name": "Upload artifacts", "status": "DONE"},
           {"name": "Validate files", "status": "DONE"},
           {"name": "Upload to Cloud Storage", "status": "SKIPPED (mock mode)"},
           {"name": "Build container image", "status": "SKIPPED (mock mode)"},
           {"name": "Register in Vertex AI Model Registry", "status": "SKIPPED (mock mode)"},
           {"name": "Store model metadata", "status": "SKIPPED (mock mode)"}],
 "metadata": {"model_name": "lgbm-iris", "display_name": "LightGBM iris",
   "description": "Custom predictor sample", "framework": "LightGBM", "framework_version": "4.6.0",
   "python_version": "3.11", "owner": "<OWNER_EMAIL>", "version": "v2", "environment": "QA",
   "labels": {"team": "fraud"}, "tags": ["custom"],
   "registration_method": "Method 2 (custom predictor)",
   "artifact_location": "gs://demo-bucket/registered-models/lgbm-iris/v2/artifacts",
   "source_location": "gs://demo-bucket/registered-models/lgbm-iris/v2/source",
   "serving_image": "us-central1-docker.pkg.dev/demo-project/mlops-repo/lgbm-iris:v2",
   "image_source": "Built by Cloud Build", "build": null,
   "serving_routes": {"predict": "/predict", "health": "/health", "port": 8080},
   "original_filename": "model.txt",
   "file_check": {"file_type": "other", "size_bytes": 48463},
   "predictor_check": {"size_bytes": 736, "functions": ["load", "predict"], "imports": ["lightgbm", "numpy", "os"]},
   "requirements": ["lightgbm==4.6.0", "numpy==1.26.4"],
   "vertex_model": "projects/demo-project/locations/us-central1/models/lgbm-iris",
   "vertex_version_id": "mock", "registered_at": "2026-11-02T19:58:58.720324Z"}}
```
In real mode `build` is `{"id": "<BUILD_ID>", "log_url": "…"}` (null with an own image, where
`image_source` is "Provided by user"), `vertex_model` is
`projects/<PROJECT_NUMBER>/locations/<REGION>/models/lgbm-iris`, `vertex_version_id` is "1" (or
"2"), and the same record is stored as `metadata.json`.

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `check_predictor` (`read_text`, `parse_predictor`, `top_level_function`, `positional_count`, `imported_modules`) | `backend/custom_model_files.py` | Empty / 1 MB / UTF-8 checks, `ast.parse`, top-level `load` (≥ 1 argument) and `predict` (≥ 2), the imports shown to the user → `{size_bytes, functions, imports}` |
| `parse_requirements`, `parse_requirement_line`, `normalize_package`, `requirement_texts` | same | `package==version` lines only (100 KB max), PEP 503 names, no repeats → list of (name, version) |
| `check_framework_pin`, `check_artifact`, `check_image_uri` | same | Framework package pinned at the Framework Version (none for Custom); artifact name pattern + size (pickles: 4a's scan); Artifact Registry URI with a tag or digest |
| `build_python_version`, `dockerfile_text`, `build_context`, `image_uri`, `custom_paths` | `backend/custom_image.py` | Python 3.9–3.12 → base image; the Dockerfile; the `.tar.gz` for Cloud Build; the image name; the GCS paths |
| `build_image`, `wait_for_build` | same | Cloud Build request (as `mlops-build-sa`, `CLOUD_LOGGING_ONLY`, `images=` push, 20-min timeout); reads the build every 10 s, gives up after 25 min |
| `choose_image`, `prepare_custom_registration` | `backend/custom_models.py` | Every check and value to register, before any cloud call |
| `custom_record`, `step_statuses`, `steps`, `mock_custom_registration` | same | The `metadata.json` record; the six statuses; mock mode |
| `upload_one`, `upload_sources`, `delete_blobs`, `upload_step` | same | GCS uploads without overwrite, remembering each file for the clean-up |
| `real_custom_registration`, `register_custom_model` | same | Upload → build → register → metadata, each error named by its step; `POST /api/models/custom` |
| `metadata_form`, `version_folder_used`, `register_in_vertex` | `backend/models.py` | The 11 shared form fields (`Depends`); the version guard for both methods; custom container routes via `plan.get` |
| `download_artifacts`, `find_artifacts_dir`, `read_instances`, `PredictionHandler`, `main` | `serving/server.py` | Inside the image: fetch the model files, load once, answer `/health` and `/predict` (400 bad body, 500 predict error) |
| `load`, `predict` | `examples/custom_model/predictor.py` | The sample: `lightgbm.Booster(model_file=…)`; argmax of the class probabilities |
| `sendRegistration`, `handleMethodChange`, `updateCustomFile` | `sections/ModelRegistry.jsx` | Builds the request for the chosen method; switching clears the last result |
| `FILE_INPUTS`, `CustomModelFiles` | `sections/CustomModelFiles.jsx` | The three pickers, the image field, the rules caption |
| `fileCheckText`, `predictorCheckText`, `buildLink`, `METADATA_ROWS` | `sections/RegistrationStatus.jsx` | Status texts; the build log link; rows with no value for this method are left out |

**Tests & checks.** 10 unit tests CF1–CF10 (`test_custom_model_files.py`), 5 unit tests CI1–CI5
(`test_custom_image.py`), 3 fake-client tests CB1–CB3 (`test_custom_image_build.py`) and 9
mock-mode API tests CA1–CA9 (`test_custom_models_api.py`), each listed in
[6.1](#61-test-inventory); MA1 and MA2 were updated. 129 tests in total pass (fresh output in
[6.2](#62-real-outputs)). Lint clean after every piece, `vite build` OK after the UI piece.
Nothing is imported, run or unpickled in any test, and no test calls Google. Real checks in
[6.4](#64-checks-i-ran-myself-cloud) items 20–27; see [6.3](#63-checks-per-part), row 4b.

**What the real checks showed** (company project, 2–3 Nov, Rohit in the portal + `gcloud`).
- Local Docker run of the sample image (free): build 57 s, `{"status": "ok"}` on `/health` and
  `{"predictions": [0, 1, 2]}` on `/predict`; image 567 MB unpacked.
- Unpinned requirements (`backend/requirements.txt` sent as the requirements file) → 400
  "Validate files: requirements.txt line 5: write it as package==version, e.g. numpy==1.26.4", no
  cloud call.
- `lgbm-iris` v1 with a Cloud Build image (after `7807fd4`): 6 × DONE, build SUCCESS in 64 s,
  Vertex version 1. Vertex has `/predict`, `/health`, port 8080 and the image
  `<REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/lgbm-iris:v1`; GCS has `artifacts/model.txt`,
  the three `source/` files and `metadata.json`.
- v2 with Rohit's own image (the v1 image): step 4 "SKIPPED (own image)", Image Source "Provided
  by user", Vertex version 2; no `build-context.tar.gz` in `v2/source/`.
- v1 again → 409 at once from the version-folder guard; no new build started.
- The first v1 tries (before `7807fd4`) found the Cloud Build wait bug below.

**Problems we hit & fixes.**
- **Cloud Build "404 Requested entity was not found" although the build succeeded.** The build is
  regional (`projects/<PROJECT_ID>/locations/<REGION>`); `create_build` worked and `gcloud builds
  describe <BUILD_ID> --region=<REGION>` showed SUCCESS (62 s), but `operation.result()` raised
  404 because the long-running-operation poller looks the regional operation up at the wrong
  address. Fix (`7807fd4`): read the build itself with `get_build` every 10 s (D8), tested with a
  fake client (CB1–CB3).
- **The 404 caused a clean-up race.** The portal took the 404 as a failed build and at once
  deleted the files it had uploaded, including `build-context.tar.gz`, while Cloud Build was still
  starting. Of 5 builds, 3 succeeded (images pushed, untagged later) and 2 failed with
  `FETCH_SOURCE_FAILED` after 19 s. Rohit deleted the untagged images afterwards; `mlops-repo`
  keeps `lgbm-iris:v1`, which both versions use, for Part 5. Remaining limit: if waiting fails for
  another reason, the same race can happen; the error message carries the build log link.
- `logging.logWriter` was first granted to Rohit's own account by mistake, then to
  `mlops-build-sa` (checked with `gcloud projects get-iam-policy`). A user-chosen build service
  account needs a logging option; `CLOUD_LOGGING_ONLY` sends the build log to Cloud Logging.
- LightGBM's wheel needs `libgomp1`, which the slim Python image leaves out → installed in the
  Dockerfile. Base image from `mirror.gcr.io` to avoid Docker Hub pull limits.
- On the laptop's Python 3.11.17, `ast.parse` on a file with a null byte raises `SyntaxError`
  with no line number (not `ValueError`) → "predictor.py could not be read as Python" (CF4).
- Method 1 and Method 2 store different files in the same version folder, so
  `if_generation_match=0` alone couldn't stop one method from reusing the other's version →
  `version_folder_used` for both (`59872e7`).
- `custom_models.py` reached 244 lines → the Cloud Build call moved into `custom_image.py`
  (`b1f66fb`), 217 lines.
- The UI's joblib note tested `!file_check.scan_complete`, which would have shown for every
  Method 2 artifact (`{"file_type": "other"}` has no `scan_complete`) → `=== false`.
- The spec asked for a new progress text and for Method 1 to look exactly as before; Rohit chose:
  the text replaces the old line, Method 1 and own-image keep 4a's wording, only a build shows the
  5-minute hint.
- The local Docker check needed the Docker daemon started first (`sudo systemctl start docker`).

**Cost.** Registration itself is free (Model Registry has no charge). A Cloud Build build takes
about a minute → ~$0.006 at $0.006 per build-minute, inside the 2,500 free build-minutes per month
per billing account (shared with the other interns). Images in Artifact Registry: 0.5 GB/month
free per billing account, then ~$0.10/GB-month. An own image costs nothing to register. No
endpoint deployed.

**Link to other parts.** Uses 0a (bucket, `mlops-repo`, ADC, `setup.sh`), 4a (metadata rules,
labels, `version_description`, `register_in_vertex`, `write_metadata`, the pickle scan for `.pkl`
artifacts, the step list and status screen) and 3b / 4a's patterns (clients inside functions, mock
check first, temporary uvicorn :8001 for the real check). Feeds Part 5: `lgbm-iris` (v1 built, v2
own image) is the custom container model to deploy, and only a deploy shows that an own image
really serves.

**Demo script.** Portal → Model Registry → "Method 2: custom predictor". Fill the form for
`lgbm-iris`, LightGBM 4.6.0, Python 3.11, QA, the next version (`v3`), choose
`examples/custom_model/predictor.py`, `requirements.txt` and `model.txt`. Either paste the v1 image
`<REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/lgbm-iris:v1` (free, under a minute) or leave it
empty for a build (~1 min, ~$0.006) → 6 steps, Image Source, the build log link, Serving Routes,
the Predictor Check "predictor.py, 736 bytes, functions: load, predict, imports: lightgbm, numpy,
os" and the Requirements row. Then version `v1` → 409. Lines to say: "the portal never runs the
predictor, it only parses it"; "the build runs as its own service account with three rights,
because pip install can run package code"; "every image answers /predict and /health on 8080".
Terminal:
```bash
curl -s http://localhost:8000/api/models | .venv/bin/python -m json.tool
gcloud storage cat gs://<BUCKET>/registered-models/lgbm-iris/v1/metadata.json   # Rohit runs gcloud
.venv/bin/pytest backend/tests/test_custom_model_files.py backend/tests/test_custom_image.py backend/tests/test_custom_image_build.py backend/tests/test_custom_models_api.py -q   # 27 passed
```

**Be ready to answer.**
- *Why Cloud Build and not Custom Prediction Routines or Docker on your laptop?* Those need a Docker daemon where the portal runs, a gcloud docker login and a large push from my machine, and they wouldn't work if the portal ran on Cloud Run. Cloud Build builds next to Artifact Registry for about $0.006 per one-minute build, inside 2,500 free build-minutes a month.
- *Isn't building a user's requirements dangerous?* `pip install` can run a package's code, so the build runs as its own service account that can only read our bucket, push to our one repository and write logs. The portal itself never imports or runs `predictor.py`: it only parses it with `ast`. Requirements must be exact `==` pins from PyPI, no URLs, paths or `-r` options.
- *How does Vertex AI talk to your container?* Through the custom container rules: Vertex sets `AIP_HTTP_PORT`, `AIP_HEALTH_ROUTE`, `AIP_PREDICT_ROUTE` and `AIP_STORAGE_URI`. Our `server.py` downloads the artifacts from `AIP_STORAGE_URI`, calls `load` once, answers `GET /health` and passes `{"instances": [...]}` to `predict` on `POST /predict`, port 8080. A user's own image must follow the same contract.
- *What went wrong in the real check?* `operation.result()` returned 404 for the regional build although it had succeeded; the portal then cleaned up and deleted the build context while Cloud Build was starting, so two builds failed fetching their source. Now I read the build itself every 10 seconds, the same call as `gcloud builds describe`, and a fake-client test covers it.
- *How do you stop a version being registered twice, even across the two methods?* Before uploading I list the version folder in GCS; if anything is there it's a 409. Each upload also has `if_generation_match=0`, so two requests at the same moment can't both win, and if a later step fails I delete what this request uploaded so the version can be retried.

### Part 5: Model Deployment
**Status of this section.** Complete: pieces 1–6 (code, 172 tests pass) and piece 7, Rohit's real
deploy on 3 Nov (two models, predictions, logging rows, clean-up; about $0.10).

**Goal.** PRD Module 5 – Model Deployment: "Deploy registered Vertex AI models directly from the
application." Deployment Configuration: "Allow users to configure: Endpoint Name, Machine Type,
Min Replica Count, Max Replica Count, Autoscaling, Accelerator Type, Accelerator Count, Traffic
Split, Service Account, Region, Log endpoint request response." Deployment Dashboard: "Display:
Endpoint Name, Endpoint ID, Model Name, Model Version, Deployment Status, Machine Type, Replica
Count, Region, Creation Time." Deployment Cost Tracking: "For every deployed endpoint display:
Estimated Hourly Cost, Estimated Daily Cost, Estimated Monthly Cost, Accelerator Cost, Current
Machine Type, Replica Count. Provide cost calculations based on endpoint configuration and
runtime." Undeploying and deleting endpoints is Module 6 (not built yet).

**Approach we took.**
0. Piece 0 (Rohit, his terminal, 3 Nov, free): checked the serving quota in asia-south1, that the
   Vertex AI service agent has `roles/aiplatform.serviceAgent` on the project, that there are 0
   endpoints, and that the BigQuery dataset `endpoint_logs` exists ([6.4](#64-checks-i-ran-myself-cloud)
   items 28–31). Prediction prices read on Google's Vertex AI pricing page (D1).
1. `3375973`: the `prediction_pricing` block and `endpoint_logs_dataset` in `config.example.yaml`
   (and `config.yaml`, never committed); `backend/deployment_rules.py` with `deployment_cost` and
   `traffic_split_after_deploy`; 13 tests P1–P6, T1–T7.
2. `dffd5fd`: deploy form checks (`check_deploy_form`) and Vertex endpoint → dashboard rows
   (`endpoint_to_rows`, `endpoint_costs`); 14 tests V1–V14 (`test_deployment_checks.py`) and 6
   tests R1–R5 + `seconds_since` (`test_deployment_rows.py`). `8035744` then moved the rows and
   per-endpoint cost into `backend/deployment_rows.py` (the rules file had reached 293 lines).
3. `ad31cad`: the routes in `backend/deployments.py`, every Vertex AI call in
   `backend/vertex_deploy.py`, mock endpoints and model versions in `mock_data.json`, 10 mock-mode
   API tests A1–A10 (deploy); two read-only real checks on a temporary uvicorn (:8001). The same
   commit added the company-ADC line to `CLAUDE.md` (Problems).
4. `1e83d07`: `formatCost` moved from `CostAnalysis.jsx` to `format.js` (the second section that
   needs it), no visible change in Cost Analysis.
5. `2fa55d9`: the Model Deployment section shows the dashboard (`DeploymentTable.jsx`, 9 PRD
   columns) and the cost per endpoint (`DeploymentCostTable.jsx`).
6. `2ddc371`: the deploy form (`DeploymentForm.jsx`), start-then-poll progress
   (`DeployProgress.jsx`), dashboard reload on start and finish; `0224cbc`: "None" shows in
   Accelerator Type, and switching Autoscaling on sets Max to Min + 1.
7. Piece 7 (Rohit, portal + `gcloud`, 3 Nov, real mode): `lgbm-iris` v1 to a new `iris-endpoint`
   (green after about 20 min), a prediction (`[0, 1, 2]`), 1 request-response logging row in
   BigQuery, `iris-classifier` v2 into the same endpoint at 50% (green after about 13 min, both
   models answering), then undeploy and delete ("Listed 0 items."). About $0.10. Results in "What
   the real deploy showed" below and [6.4](#64-checks-i-ran-myself-cloud) items 32–37.
8. These notes (`5: dev notes`, after piece 7).

**Why this way, not another.**
| Choice | Used | Not used | Why |
|---|---|---|---|
| Prices (D1) | A separate `prediction_pricing` block: Vertex AI online prediction for custom-trained models, asia-south1, on-demand list prices, USD per hour, read on Google's pricing page (Prediction and explanation, Mumbai) on 3 Nov and checked against Google's per-node prices. E2: $0.0301288 per vCPU, $0.0040376 per GB → e2-standard-2 = 2 × 0.0301288 + 8 × 0.0040376 = **$0.0925584**; N1: $0.042 / $0.006 → n1-standard-2 = **$0.129**; T4 **$0.448**. `hours_per_month: 730` | The training prices in `pricing:` (Module 2: T4 $0.4715, E2 $0.0301 / $0.00404, N1 $0.0436 / $0.00585) | Deployed endpoints are billed at **prediction** prices, which differ from training prices. Billed per replica (node) in 30-second steps for as long as a model is deployed, even with no traffic; no separate disk charge; 730 h is Google's convention for monthly estimates. The table has the same shape as the training one, so `deployment_cost` reuses `costs.compute_cost_per_hour` and `costs.accelerator_cost_per_hour`; `costs.py` is unchanged. "The deploy form only offers machine types listed here, so every deployment has a known price" (`config.example.yaml`) |
| Cost formula (D2) | hourly = (machine + accelerators) × replicas; daily = hourly × 24; monthly = hourly × 730; accelerator cost per hour shown on its own; replicas = Vertex's available replicas, else the minimum; cost so far = hourly × time since the model was deployed; an unknown price → every money field `None` ("Not available"), never 0; an empty endpoint costs 0. Per endpoint = the sum of its deployed models | Billing export (Module 2 Approach 1); counting an unknown price as 0 | PRD "Provide cost calculations based on endpoint configuration and runtime". "Vertex may not report available replicas; the minimum is what is always running" (`deployment_rows.py`). "An unknown price is shown as 'not available', never as 0" (`deployment_rules.py`). A sum stays `None` once any part is `None`: "an unknown price can't be added up". The per-endpoint sum is the PRD's "for every deployed endpoint". Cost so far assumes the current replica count (the caption says so) |
| Traffic split (D3) | `traffic_split_after_deploy(current_split, new_percentage)`: key `"0"` = the model being deployed (Vertex's convention in `deploy_model`); an endpoint with no models needs 100; the old models share `100 − new` (each rounded down, then leftover 1% at a time to the old models in order); with 0% left they are left out (Vertex gives unlisted models 0%) | Asking the user for every model's percentage | "Same rule as the Vertex SDK's Endpoint._allocate_traffic" (`deployment_rules.py`). The split is worked out **before** anything is created, "so a bad split creates nothing" (`deployments.py`). Models left at 0% stay deployed and are still billed (form helper text) |
| Autoscaling (D4) | Off → Max = Min (fixed replicas); on → Max > Min and a target CPU utilization % (default 60, Vertex's default), sent as an `AutoscalingMetricSpec` on `aiplatform.googleapis.com/prediction/online/cpu/utilization`; switching it on sets Max to Min + 1 (`0224cbc`) | A separate autoscaling form | "Without autoscaling Vertex runs a fixed number of replicas, so max is always min"; "With autoscaling on, Max must be greater than Min, so switching it on starts one above Min" (`ModelDeployment.jsx`). The CPU target is only checked when autoscaling is on |
| Form checks and region (D5) | `check_deploy_form` raises the **first** problem as a 400 with the field's name: model and version chosen, endpoint name `^[a-z][a-z0-9_-]{0,62}$`, region = the config region, machine type in `prediction_pricing`, Min ≥ 1, the D4 rules, accelerator in the table, GPUs only on N1, count 1 / 2 / 4, no count without a GPU, traffic 0–100, service account email. The Region select offers only the config region | Letting Vertex reject a bad deploy after an endpoint was created | "Vertex AI deploys a model only to an endpoint in the model's own region" and our models are registered in one region (message and comment in `deployment_rules.py`). "E2 machines can't take GPUs; of our priced machines only N1 can". Pydantic (`DeployRequest`) checks the types first, so text in a number field is a 422 |
| Service account (D6) | Default `mlops-pipeline-sa` (`pipeline_service_account` in `config.yaml`); empty = Vertex AI's default serving account (the field is then left out of `DeployedModel`) | Always Vertex's default | The PRD lists Service Account; endpoints run as our least-privilege account (`CLAUDE.md`: "Pipelines and endpoints run as the service account mlops-pipeline-sa"). Google documents read access to the `AIP_STORAGE_URI` copy of the model files only for the default account; whether a custom account can read it was checked in the real deploy. **Answered (piece 7, 3 Nov): yes.** `lgbm-iris` deployed as `mlops-pipeline-sa` loaded its model files and answered `[0, 1, 2]` (`describe` shows `serviceAccount: mlops-pipeline-sa@…`); no change needed |
| Request-response logging (D7) | An endpoint setting chosen at creation: `enable_request_response_logging`, sampling 1.0, destination `bq://<PROJECT_ID>.endpoint_logs` (`endpoint_logs_dataset`); Vertex creates the table `request_response_logging` and the Vertex AI service agent (`roles/aiplatform.serviceAgent` on the project) writes it. Deploying into an existing endpoint keeps the endpoint's own setting, and the response says which | A per-model setting; the portal writing rows itself | Logging belongs to the endpoint, not the deployed model. The dataset is created by the project owner (needs `bigquery.datasets.create`, `config.example.yaml`). **Answered (piece 7, 3 Nov):** Vertex created `request_response_logging` (partitioned by hour on `logging_time`) and wrote 1 row for the first prediction, about 5–18 min later; the service agent's project role is enough (no dataset binding needed), and a custom container is logged too. Vertex stores the destination as `bq://<PROJECT_ID>.endpoint_logs.request_response_logging` (it adds the table name to our dataset-only URI) |
| Start-then-poll (D8) | `POST /api/deployments` checks, finds or creates the endpoint, works out the split, then calls `EndpointServiceClient.deploy_model` **without waiting** and returns the operation ID; the browser polls `GET /api/deployments/operations/{endpoint_id}/{operation_id}` every 15 s | The SDK's `Model.deploy` / `Endpoint.deploy`; one long request as in Module 4 | "The SDK's deploy() waits the whole 10-20 minutes; this client returns at once and the browser polls" (`vertex_deploy.py`). Known limit: a page reload loses the progress box; Refresh shows the result later (the box says so) |
| Files (D9) | Four backend files, one job each: `deployment_rules.py` (pure rules), `deployment_rows.py` (endpoint → rows + per-endpoint cost), `deployments.py` (routes, mock mode, each step's error message), `vertex_deploy.py` (every Google call, values passed in); frontend `ModelDeployment.jsx` (all state and logic, 209 lines accepted) + display-only `DeploymentForm`, `DeployProgress`, `DeploymentTable`, `DeploymentCostTable`; `formatCost` moved to `format.js` | One `deployments.py` | Same idea as Module 4 (`custom_models.py` + `custom_image.py`): each file can be tested and explained on its own, and each stays near 200 lines. `vertex_deploy.py` "Project, region and the form are passed in; errors are raised as they come, and deployments.py turns them into the step's 400 / 502 message (like custom_image.py)" |
| Machine and quota (D10) | Default and cheapest machine **e2-standard-2**: $0.0926/h, $2.22/day, $67.57/month (730 h). Quota (piece 0, 3 Nov): `custom_model_serving_cpus` asia-south1 4,500, T4 GPUs 14 | Larger default machines | A forgotten e2-standard-2 node would use the whole $12–15 budget in about 5.5 days, so the cheapest machine is the default and every endpoint is undeployed after each session |

Decisions D1–D10 were agreed in the planning chat on 3 Nov.

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `3375973` | 5: prediction price table (asia-south1) and deployment cost / traffic split functions with hand-checked tests | `config.example.yaml`, `backend/deployment_rules.py`, `backend/tests/test_deployment_rules.py` | `prediction_pricing`, `endpoint_logs_dataset`; `deployment_cost`, `traffic_split_after_deploy`; P1–P6, T1–T7 | The cost and split maths fixed and tested before any route |
| `dffd5fd` | 5: deploy form checks (region, machine, replicas/autoscaling, accelerators, traffic, service account) and Vertex endpoint -> dashboard rows and per-endpoint cost | `backend/deployment_rules.py`, `backend/tests/test_deployment_checks.py`, `backend/tests/test_deployment_rows.py` | `check_deploy_form`, `check_replicas`, `check_accelerator`; `seconds_since`, `endpoint_to_rows`, `deployed_model_row`, `empty_endpoint_row`, `endpoint_costs`; V1–V14, R1–R5, `seconds_since` test | Every rule and the Vertex dict → row mapping tested on hand-made endpoint dicts |
| `8035744` | 5: move dashboard rows and per-endpoint cost into deployment_rows.py (keeps both files under 200 lines) | `backend/deployment_rows.py`, `backend/deployment_rules.py`, `backend/tests/test_deployment_rows.py` | Moved unchanged (with `MONEY_FIELDS` and the `datetime` import); test import changed | `deployment_rules.py` was 293 lines (~200-line rule); now 148 + 150 |
| `ad31cad` | 5: deployment routes - options, endpoint list with cost, start deploy (create endpoint, traffic split, deploy_model without waiting), poll operation; mock mode + API tests | `backend/deployments.py`, `backend/vertex_deploy.py`, `backend/main.py`, `backend/mock_data.json`, `backend/tests/test_deployments_api.py`, `CLAUDE.md` | Four routes, `DeployRequest`, the Vertex calls; router; mock `deployments` + `model_versions`; A1–A10; company-ADC line in `CLAUDE.md` | The API works in mock mode and reads the real project (curl on :8001) before any UI |
| `1e83d07` | 5: move formatCost to format.js (shared by Cost Analysis and Model Deployment) | `frontend/src/format.js`, `CostAnalysis.jsx`, `CostBreakdown.jsx`, `ActualCostCards.jsx`, `CostTrends.jsx`, `CLAUDE.md` | `formatCost` exported from `format.js`; the `formatCost` props removed; `CLAUDE.md` "(times, durations, labels, costs)" | Agreed on 28 Oct: it moves when a second section needs it; no visible change |
| `2fa55d9` | 5: deployment dashboard (9 PRD columns) and cost per endpoint (hourly / daily / monthly / accelerator / so far) | `frontend/src/api.js`, `StatusChip.jsx`, `ModelDeployment.jsx`, `DeploymentTable.jsx`, `DeploymentCostTable.jsx` | `getDeployments`; `DEPLOYED` chip green; dashboard + cost tables + pricing caption | Read-only screen first, checked on the real (empty) project |
| `2ddc371` | 5: deploy form (PRD settings) with start-then-poll progress (operation polled every 15 s), dashboard reload on start and finish | `frontend/src/api.js`, `ModelDeployment.jsx`, `DeploymentForm.jsx`, `DeployProgress.jsx` | `postJson`, `getDeploymentOptions`, `startDeployment`, `getDeploymentStatus`; form state and rules; polling effect; progress / success / error alerts | PRD Deployment Configuration |
| `0224cbc` | 5: deploy form polish - Accelerator Type shows None, switching Autoscaling on sets Max to Min + 1 | `DeploymentForm.jsx`, `ModelDeployment.jsx` | `SHOW_NONE` slot props; the Max rule in `changedForm` | Two small fixes from the mock browser check, before the real deploy |

**Files created or changed.** New: `backend/deployment_rules.py`, `backend/deployment_rows.py`,
`backend/deployments.py`, `backend/vertex_deploy.py`, `backend/tests/test_deployment_rules.py`,
`test_deployment_checks.py`, `test_deployment_rows.py`, `test_deployments_api.py`,
`frontend/src/sections/DeploymentForm.jsx`, `DeployProgress.jsx`, `DeploymentTable.jsx`,
`DeploymentCostTable.jsx`. Changed: `config.example.yaml` (two blocks), `CLAUDE.md` (company ADC,
"costs" in the helpers rule), `backend/main.py` (router), `backend/mock_data.json`
(`_deployments_note`, `deployments`, `model_versions`), `frontend/src/api.js`, `format.js`,
`StatusChip.jsx`, `ModelDeployment.jsx` (placeholder replaced), `CostAnalysis.jsx`,
`CostBreakdown.jsx`, `ActualCostCards.jsx`, `CostTrends.jsx`. Sizes now: `deployment_rules.py`
148, `deployment_rows.py` 150, `deployments.py` 207, `vertex_deploy.py` 106,
`test_deployment_rules.py` 109, `test_deployment_checks.py` 104, `test_deployment_rows.py` 165,
`test_deployments_api.py` 135, `ModelDeployment.jsx` 209, `DeploymentForm.jsx` 187,
`DeployProgress.jsx` 47, `DeploymentTable.jsx` 69, `DeploymentCostTable.jsx` 69, `api.js` 107,
`format.js` 39, `StatusChip.jsx` 18, `CostAnalysis.jsx` 93 (was 108), `CostTrends.jsx` 134.

**Data flow (deploy one model).** Model Deployment opens → `loadDeployments()` + `loadOptions()`
→ `getDeploymentOptions()` → `GET /api/deployments/options` → `deployment_options` (mock:
`model_versions`; real: `vertex_deploy.model_versions` = `Model.list` + `ModelRegistry(model).list_versions()`
per model, versions sorted by number; machine prices from `deployment_cost(name, "", 0, 1, None,
pricing)`) → `defaultForm(options)` (first model, its "default" version, `<model>-endpoint`, first
machine, 1 / 1, traffic 100, `mlops-pipeline-sa`, logging off) → the user edits (`changedForm`:
a new Model resets Version and Endpoint Name; Max follows Min with autoscaling off; a GPU sets count
1) → "Deploy" → `startDeployment(form)` → `postJson('/api/deployments', …)` → `start_deployment`
(Pydantic `DeployRequest`, 422 on wrong types) → `check_deploy_form` (400) → mock:
`mock_deployment` / real: `real_deployment` → `existing_endpoint` (`model_version_exists` →
400 if not; `endpoints_called` by display name → 400 if two or more; the existing endpoint's
`traffic_split` and logging setting; other Google errors → 502) → `split_after_deploy` (400
"Traffic Split: …") → new endpoint: `vertex_deploy.create_endpoint` (502 "Create endpoint failed:
…") → `build_deployed_model` + `start_deploy` (`deploy_model`, returns at once; 502 "Start
deployment failed …", with a note when the endpoint was just created and is empty) →
`deploy_response` → `pending` state → `loadDeployments()` → every 15 s
`getDeploymentStatus(endpoint_id, operation_id)` → `deployment_status` (IDs must be digits →
`operation_status` → `get_operation`) → `{done, error}` → done without error: success alert +
`loadDeployments()`; with error: "Deployment failed: …"; a failed poll: "Could not read the
deployment status: … use Refresh later".

**Data flow (dashboard).** `loadDeployments()` → `getDeployments()` → `GET /api/deployments` →
`list_deployments` (mock: `deployments`; real: `vertex_deploy.endpoint_dicts` =
`[endpoint.to_dict() for endpoint in Endpoint.list(order_by="create_time desc")]`; error → 502
"Could not list endpoints from Vertex AI: …") → `endpoint_to_rows(endpoint, prediction_pricing,
now)` each → `endpoint_costs(rows)` → `DeploymentTable` + `DeploymentCostTable`.

Response of `GET /api/deployments/options` in mock mode (abridged):
```json
{"region": "asia-south1", "currency": "USD",
 "default_service_account": "mlops-pipeline-sa@<PROJECT_ID>.iam.gserviceaccount.com",
 "machine_types": [{"name": "e2-standard-2", "hourly_cost": 0.0925584},
                   {"name": "e2-standard-4", "hourly_cost": 0.1851168},
                   {"name": "n1-standard-2", "hourly_cost": 0.129},
                   {"name": "n1-standard-4", "hourly_cost": 0.258}],
 "accelerator_types": ["NVIDIA_TESLA_T4"], "accelerator_counts": [1, 2, 4],
 "logging_dataset": "endpoint_logs",
 "models": [{"model_name": "iris-classifier", "display_name": "Iris classifier",
             "versions": [{"version_id": "1", "version_aliases": ["v1"]},
                          {"version_id": "2", "version_aliases": ["v2", "default"]}]}, "…"]}
```
Request body of `POST /api/deployments` (A4, into the mock CHURN endpoint) and its response:
```json
{"model_name": "churn-xgb", "version_id": "1", "endpoint_name": "churn-endpoint",
 "region": "asia-south1", "machine_type": "e2-standard-2", "min_replica_count": 1,
 "max_replica_count": 1, "autoscaling": false, "target_cpu_utilization": 60,
 "accelerator_type": "", "accelerator_count": 0, "traffic_percentage": 50,
 "service_account": "mlops-pipeline-sa@<PROJECT_ID>.iam.gserviceaccount.com", "log_requests": true}
```
```json
{"status": "DEPLOYING", "model_name": "churn-xgb", "version_id": "1",
 "endpoint_name": "churn-endpoint", "endpoint_id": "2222", "endpoint_created": false,
 "operation_id": "mock-operation", "traffic_split": {"3001": 40, "3002": 10, "0": 50},
 "request_response_logging": false}
```
`GET /api/deployments/operations/{endpoint_id}/{operation_id}` → `{"done": true, "error": null}` in
mock mode; in real mode `done` stays false until Vertex finishes, and `error` is Google's message.

One dashboard row and one per-endpoint cost (mock endpoints, at the tests' `NOW` = 3 Nov 06:30 UTC):
```json
{"endpoint_name": "iris-endpoint", "endpoint_id": "1111", "region": "asia-south1",
 "request_response_logging": true, "deployed_model_id": "2001", "model_name": "iris-classifier",
 "model_version": "1", "status": "DEPLOYED", "machine_type": "e2-standard-2",
 "accelerator_type": null, "accelerator_count": 0, "min_replica_count": 1, "max_replica_count": 1,
 "replica_count": 1, "traffic_percentage": 100,
 "service_account": "mlops-pipeline-sa@demo-project.iam.gserviceaccount.com",
 "create_time": "2026-11-03T06:00:00Z", "running_seconds": 1800,
 "cost": {"hourly_cost": 0.0925584, "daily_cost": 2.2214016, "monthly_cost": 67.567632,
          "accelerator_cost_per_hour": 0, "cost_so_far": 0.0462792, "price_known": true}}
```
```json
{"endpoint_name": "churn-endpoint", "endpoint_id": "2222",
 "machine_types": "n1-standard-4, e2-standard-2", "replica_count": 3,
 "hourly_cost": 1.5045584, "daily_cost": 36.1094016, "monthly_cost": 1098.327632,
 "accelerator_cost_per_hour": 0.896, "cost_so_far": 1.4582309, "running_seconds": 3599.877,
 "price_known": true}
```
An endpoint with no model is one row with status "NO MODEL DEPLOYED", replicas 0 and every cost 0.
Real mode on 3 Nov (before piece 7): `{"region": "asia-south1", "currency": "USD", "deployments": [], "endpoint_costs": []}`.

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `deployment_cost` | `backend/deployment_rules.py` | Hourly / daily / monthly / accelerator per hour / so far for one deployed model; all `None` and `price_known` False for an unknown price |
| `traffic_split_after_deploy` | same | The endpoint's split once the new model (`"0"`) gets its percentage; the SDK's rounding rule; never changes its input |
| `check_deploy_form`, `check_replicas`, `check_accelerator` | same | The deploy form's checks in order, first problem as `ValueError` |
| `seconds_since`, `free_cost` | `backend/deployment_rows.py` | RFC 3339 time → seconds to now (0–9 fractional digits); the all-zero cost of an empty endpoint |
| `endpoint_to_rows`, `deployed_model_row`, `empty_endpoint_row` | same | One `endpoint.to_dict()` → one row per deployed model (or one "NO MODEL DEPLOYED" row) with its cost |
| `endpoint_costs`, `add_row_to_endpoint`, `add_or_none` | same | Cost per endpoint in first-seen order; a sum stays `None` once a part is `None` |
| `DeployRequest` | `backend/deployments.py` | The JSON body; Pydantic gives 422 for wrong types |
| `deployment_options`, `list_deployments`, `start_deployment`, `deployment_status` | same | The four routes |
| `mock_deployment`, `existing_endpoint`, `real_deployment` | same | Mock checks on `mock_data.json`; real: version check, endpoint lookup, split, create, start, each error with its own message |
| `version_missing`, `check_endpoint_count`, `split_after_deploy`, `deploy_response` | same | Shared 400s and the response for both modes |
| `model_versions`, `endpoint_dicts` | `backend/vertex_deploy.py` | The form's models with all versions; every endpoint as `to_dict()` |
| `model_version_exists`, `endpoints_called`, `create_endpoint` | same | `Model("<name>@<version>")` (`NotFound` → False); endpoints by display name; `Endpoint.create` with the logging options |
| `build_deployed_model`, `start_deploy`, `operation_status`, `endpoint_client` | same | The `DeployedModel` message (machine, GPUs, replicas, autoscaling, service account); `deploy_model` without waiting; `get_operation`; the regional low-level client |
| `postJson`, `getDeploymentOptions`, `getDeployments`, `startDeployment`, `getDeploymentStatus` | `frontend/src/api.js` | JSON POST; the four Module 5 calls |
| `defaultVersion`, `defaultForm`, `changedForm` | `sections/ModelDeployment.jsx` | The "default" version; starting values; the form rules |
| `loadDeployments`, `loadOptions`, `handleDeploy`, the polling `useEffect` | same | Loading, starting a deploy, polling every 15 s until done |
| `SelectField`, `InputField`, `selectChoices`, `SHOW_NONE` | `sections/DeploymentForm.jsx` | The form's inputs; the select choices from the options; "None" shown for an empty value |
| `splitText` | `sections/DeployProgress.jsx` | `{"3001": 40, "3002": 10, "0": 50}` → "3001: 40%, 3002: 10%, this model: 50%" |
| `DEPLOYMENT_COLUMNS`, `machineText`, `replicaText` | `sections/DeploymentTable.jsx` | The 9 PRD columns; "n1-standard-4 + 1 NVIDIA_TESLA_T4"; "2 (min 1, max 3)" |
| `COST_COLUMNS`, `runningText` | `sections/DeploymentCostTable.jsx` | The per-endpoint cost columns; whole seconds for `formatDuration` |
| `formatCost` | `frontend/src/format.js` | 4 decimals, currency symbol, optional sign (moved from `CostAnalysis.jsx` in `1e83d07`) |

**Tests & checks.** 13 unit tests P1–P6, T1–T7 (`test_deployment_rules.py`), 14 V1–V14
(`test_deployment_checks.py`), 6 R1–R5 + `seconds_since` (`test_deployment_rows.py`) and 10
mock-mode API tests A1–A10 (deploy) (`test_deployments_api.py`), each listed in
[6.1](#61-test-inventory); 172 tests in total pass (fresh output in [6.2](#62-real-outputs)). Lint
clean after every frontend piece, `vite build` OK. No test calls Google. Real read-only checks on
:8001 and :8000 ([6.2](#62-real-outputs)), piece 0's cloud checks ([6.4](#64-checks-i-ran-myself-cloud)
items 28–31); see [6.3](#63-checks-per-part), row 5. The real deploy (piece 7, 3 Nov):
[6.4](#64-checks-i-ran-myself-cloud) items 32–37 and "What the real deploy showed" below.

**Browser checks** (mock mode, 1366 px, no console errors; from the planning chat, 3 Nov, after
`2ddc371`). Form defaults: `iris-classifier` "2 (v2, default)", `iris-classifier-endpoint`,
asia-south1, "e2-standard-2 ($0.0926 per hour per replica)", Min 1 / Max 1 (Max greyed out), traffic
100, `mlops-pipeline-sa`, logging off. A new endpoint: the blue box "Deploying iris-classifier version
2 to iris-classifier-endpoint (new endpoint)… Traffic split: this model: 100%", green after about
15 s. Choosing `churn-xgb` reset the version to "2 (v2, default)". Into `churn-endpoint` at 50%:
"(existing endpoint) … Traffic split: 3001: 40%, 3002: 10%, this model: 50% · Request-response
logging: Off". A new endpoint at 50% → the red "Traffic Split: This endpoint has no deployed models
yet …". Autoscaling on → Max editable and "Target CPU utilization % 60"; T4 → count 1. The two
small issues found (blank Accelerator Type, Max = Min after switching autoscaling on) were fixed in
`0224cbc`.

**What the real deploy showed** (piece 7, 3 Nov, Rohit: the portal in real mode and his terminal;
about $0.10; commands and outputs in [6.4](#64-checks-i-ran-myself-cloud) items 32–37).
- **First deploy.** Form: `lgbm-iris` version 1, `iris-endpoint` (new), e2-standard-2, Min / Max 1,
  autoscaling off, no accelerator, traffic 100, `mlops-pipeline-sa`, request-response logging
  ticked. Clicked about 17:02 IST; the endpoint was created at 17:02:30; the blue box showed
  "Deploying lgbm-iris version 1 to iris-endpoint (new endpoint) … Traffic split: this model: 100%
  … Request-response logging: On". Green about 20 min after the click: "Deployed lgbm-iris version
  1 to iris-endpoint. It is billed every hour until it is undeployed." The deployed model's
  `createTime` was 17:06:02 (about 3.5 min after the click), so "Running for" counts from then.
- **The endpoint list during a deploy.** `GET /api/deployments` still showed 0 endpoints for about
  1–2 minutes after the endpoint was created (Vertex's list lags). Then `iris-endpoint` appeared
  with status **NO MODEL DEPLOYED** and stayed so for the whole deploy: Vertex lists a deployed
  model only once it is ready. That is why the portal follows the operation (D8), not the list.
- **Dashboard row and cost** (= P1): `iris-endpoint`, `<ENDPOINT_ID>`, `lgbm-iris`, 1, DEPLOYED,
  e2-standard-2, "1 (min 1, max 1)", asia-south1; $0.0926 / $2.2214 / $67.5676 per hour / day /
  month, accelerator $0.0000.
- **`gcloud ai endpoints describe`:** machine type e2-standard-2, min / max 1, display name
  `lgbm-iris-v1`, model `projects/<PROJECT_NUMBER>/…/models/lgbm-iris`, `modelVersionId` '1',
  `serviceAccount` `mlops-pipeline-sa@…`, `status.availableReplicaCount` 1, `trafficSplit`
  `{<LGBM_DEPLOYED_MODEL_ID>: 100}`, logging enabled with sampling 1.0 and `outputUri`
  `bq://<PROJECT_ID>.endpoint_logs.request_response_logging` (Vertex added the table name to our
  dataset-only URI).
- **Prediction on Vertex:** the three iris rows → `[0, 1, 2]`, `deployedModelId`
  `<LGBM_DEPLOYED_MODEL_ID>`, `modelDisplayName` "LightGBM iris", `modelVersionId` "1". The first
  real proof that the 4b Method 2 image (Cloud Build, `serving/server.py`) serves on Vertex.
- **D6 answered:** the custom service account `mlops-pipeline-sa` can read Vertex's
  `AIP_STORAGE_URI` copy of the model files; no change needed.
- **D7 answered:** about 5–18 min after the prediction, `bq ls` showed the table
  `request_response_logging` (created by Vertex, partitioned by hour on `logging_time`) and a
  `COUNT(*)` gave 1 row. The Vertex AI service agent's project role
  (`roles/aiplatform.serviceAgent`) is enough to write into `endpoint_logs`, with no dataset
  binding; a custom container is logged too.
- **Second model at 50%** (= P2): `iris-classifier` version 2 into the existing `iris-endpoint`,
  traffic 50 → "(existing endpoint) … Traffic split: <LGBM_DEPLOYED_MODEL_ID>: 50%, this model: 50%
  … Request-response logging: On" (the endpoint's own setting); green after about 13 min
  (`createTime` 17:32:32). Dashboard: two rows (`lgbm-iris` 1, `iris-classifier` 2), both DEPLOYED;
  endpoint cost $0.1851 / $4.4428 / $135.1353, replica count 2. `describe`: display names
  `lgbm-iris-v1` and `iris-classifier-v2`, `trafficSplit` 50 / 50. 14 predictions (4 + 10): 11
  answered by `lgbm-iris` and 3 by `iris-classifier` (a small sample of a 50 / 50 split), every
  one `[0, 1, 2]`, so the prebuilt sklearn container works too.
- **Clean-up:** the order matters (Problems below); it ended with `gcloud ai endpoints list` →
  "Listed 0 items.".

**Problems we hit & fixes.**
- **Company ADC expired and `gcloud auth application-default login` is blocked.** The first real
  check on :8001 got 502 "… Reauthentication is needed. Please run `gcloud auth application-default
  login` …"; that command then showed "Access blocked: Your institution's admin needs to review
  Google Auth Library" (Error 400: access_not_configured). The working route (used since 28 Oct,
  [6.4](#64-checks-i-ran-myself-cloud) item 2): `gcloud auth login <COMPANY_ACCOUNT> --update-adc
  --force` (the allowed Cloud SDK client also writes ADC), then restart uvicorn. Now a line in
  `CLAUDE.md` (`ad31cad`).
- `deployment_rules.py` reached 293 lines with the rows → `deployment_rows.py` (`8035744`), 148 +
  150 lines; the row tests were already in their own file (`test_deployment_rows.py`), so no test
  file passes ~200.
- The first `deployments.py` was 288 lines → every Google call moved to `vertex_deploy.py`
  (commit body of `ad31cad`), 207 + 106.
- `seconds_since` was planned to trim fractional seconds to 6 digits; Python 3.11's `fromisoformat`
  already reads 0, 3, 6 or 9 digits and keeps 6 ("to_dict() writes 0, 3, 6 or 9 fractional digits;
  Python 3.11's fromisoformat reads all of them", `deployment_rows.py`), so no trim; R2 has a
  9-digit time on purpose.
- The SDK's `deploy()` waits 10–20 minutes → the low-level `EndpointServiceClient.deploy_model`
  plus polling (D8).
- `endpoint.traffic_split` makes its own call to Vertex → read inside the step's `try`, so a failure
  is a 502 "Could not read the model or endpoint from Vertex AI", not a 500.
- MUI shows an empty box for the value `''` → `displayEmpty` + a shrunk label on Accelerator Type
  only (`0224cbc`).
- Switching Autoscaling on left Max = Min, which the backend rejects → Max = Min + 1 (`0224cbc`).
- JavaScript lists number-like keys first, so `"0"` would come first → `splitText` adds "this
  model" last by hand.
- The frontend bundle is now **899.84 kB** at `0224cbc` (the 848 kB in older notes is the 30 Oct
  size); the same Recharts chunk-size warning, not an error.
- **Clean-up order (piece 7; important for Part 6).** `undeploy-model` of a model that still has
  traffic while another model stays failed with FAILED_PRECONDITION "The endpoint's traffic split
  includes ID of the DeployedModel to be undeployed … Please update your traffic_split mapping";
  `endpoints delete` failed while models were deployed ("has deployed or being-deployed
  DeployedModel(s). Please undeploy all DeployedModel(s) before deleting the Endpoint"). Working
  order: `undeploy-model --deployed-model-id=<IRIS_DEPLOYED_MODEL_ID>
  --traffic-split=<LGBM_DEPLOYED_MODEL_ID>=100`, then `undeploy-model
  --deployed-model-id=<LGBM_DEPLOYED_MODEL_ID>` (the last model needs no split), then `endpoints
  delete --quiet`. Part 6's undeploy must send the new split for the remaining models (the reverse
  of `traffic_split_after_deploy`), and its delete must refuse an endpoint that still has models.
- Vertex's endpoint list lags 1–2 minutes behind a new endpoint, and a model that is still deploying
  is not listed (piece 7) → the dashboard shows NO MODEL DEPLOYED during a deploy; the progress box
  follows the operation (D8), so nothing in the code changed.
- `gcloud … --format="value(...)"` prints the predictions `[0, 1, 2]` as ";1;2" (the 0 shows as
  blank); cosmetic, `--format=json` shows them right.

**Cost.** Building and testing Part 5 cost nothing (mock mode, unit tests, free list / read calls).
A deployed e2-standard-2 costs $0.0926/h per replica until it is undeployed. Piece 7 estimate: about
$0.05 with one model, about $0.12 with the optional second model. Actual: **about $0.10 (about
₹9)**: one e2-standard-2 node for about 48 min plus one for about 18 min.

**Link to other parts.** Uses 2a (`costs.compute_cost_per_hour`, `accelerator_cost_per_hour` on
the prediction table), 2b (`formatCost`, now in `format.js`), 1a/1b/1c (`StatusChip`, the columns
array, Refresh, `formatTime`, `formatDuration`), 4a/4b (the registered models: `iris-classifier`
with its prebuilt sklearn container, `lgbm-iris` with the Cloud Build image; `mlops-pipeline-sa`)
and their route patterns (mock check first, Google calls in their own file, temporary uvicorn :8001
for the real check). Feeds Module 6 (Endpoint Management): undeploy, delete, details and refresh
will reuse `endpoint_to_rows` and `vertex_deploy.py`. From piece 7: Module 6's undeploy must send
the new traffic split for the models that stay (the reverse of `traffic_split_after_deploy`), and
its delete must refuse an endpoint that still has models.

**Demo script.** In **mock mode** (a real deploy costs money and takes 10–20 minutes): Portal →
Model Deployment. Show the dashboard (4 rows, the T4 row "n1-standard-4 + 1 NVIDIA_TESLA_T4",
"2 (min 1, max 3)") and the cost table (churn: $1.5046/h, $36.1094/day, $1,098.3276/month,
accelerator $0.8960/h) with the pricing caption. Deploy `churn-xgb` v1 into `churn-endpoint` at 50%
→ "3001: 40%, 3002: 10%, this model: 50%", green after 15 s. Then a new endpoint at 50% → the red
"must get 100%". Lines to say: "endpoints are billed per replica every 30 seconds while deployed,
even with no traffic, so the cheapest machine is the default"; "the deploy starts and the browser
polls; the SDK would block for 15 minutes"; "the split is the SDK's own rule, worked out before
anything is created". If asked whether it works for real: on 3 Nov `iris-endpoint` ran
`lgbm-iris` 1 and `iris-classifier` 2 at 50 / 50, both DEPLOYED, $0.1851/h with replica count 2,
every prediction `[0, 1, 2]`, the logging row in BigQuery, about $0.10 in total, then removed
([6.4](#64-checks-i-ran-myself-cloud) items 32–37). Terminal:
```bash
curl -s http://localhost:8000/api/deployments | .venv/bin/python -m json.tool
.venv/bin/pytest backend/tests/test_deployment_rules.py backend/tests/test_deployment_checks.py backend/tests/test_deployment_rows.py backend/tests/test_deployments_api.py -q   # 43 passed
gcloud ai endpoints list --region=asia-south1      # Rohit runs gcloud; must be 0 after a session
```

**Be ready to answer.**
- *How do you calculate an endpoint's cost?* Per deployed model: (vCPUs × vCPU price + GB × memory price + GPUs × GPU price) × replicas per hour, from Vertex's online prediction list prices in `config.yaml` (not the training prices); × 24 per day, × 730 per month; cost so far = hourly × time since the model was deployed. The endpoint's cost is the sum of its models. An unknown price shows "Not available", never $0.
- *Why not the SDK's `deploy()`?* It waits for the whole deployment, 10–20 minutes, inside one request. I call the low-level `deploy_model`, which returns a long-running operation at once; the browser asks every 15 seconds whether it is done.
- *How does the traffic split work when you add a model?* The new model gets its percentage; the old ones share the rest in the same proportions, rounded down, and the leftover percent goes to them one at a time, the same rule as the Vertex SDK. An empty endpoint needs 100. A model left at 0% still runs and is still billed.
- *What if a deploy fails halfway?* Every step has its own message. The split and all checks run before anything is created; if starting the deploy fails after a new endpoint was created, the message says the endpoint is empty and costs nothing.
- *Why only four machine types and one region?* Every machine in the form has a known price, so every deployment has a known cost, and a model can only be deployed in its own region, which is where we register them.
- *How do you avoid surprise bills?* The cheapest machine is the default (a forgotten one would use the whole $12–15 budget in about 5.5 days), the cost table shows the monthly figure, and every endpoint is undeployed and deleted after each session (`gcloud ai endpoints list` → 0).
- *Did you deploy for real?* Yes, on 3 Nov: `lgbm-iris` (my own container) and `iris-classifier` (Google's sklearn container) on one e2-standard-2 endpoint at 50 / 50; every prediction was `[0, 1, 2]`, the request was logged in BigQuery, and it cost about $0.10 before I removed it.
- *Why does the dashboard say NO MODEL DEPLOYED while a deploy runs?* Vertex lists a deployed model only once it is ready, so the endpoint looks empty for the 10–20 minutes. That's why the progress box follows the deploy operation itself.
- *How do you undeploy a model that still gets traffic?* Vertex refuses (FAILED_PRECONDITION) unless the request also gives the new split for the models that stay, and an endpoint can only be deleted once it has no models. Module 6 will send that split, the reverse of the deploy rule.

### Part 6: Endpoint Management
**Status of this section.** Complete: pieces 1–5 (code, 196 tests pass), the mock browser check
and Rohit's real check on 3 Nov (deploy two models, read active predictions, undeploy both from
the portal, delete the endpoint; about $0.12).

**Goal.** PRD Module 6 – Endpoint Management: "Allow administrators to safely manage deployed
models." Features: "List deployed endpoints, View deployment details, Undeploy a model from an
endpoint, Delete endpoint (if no models remain), Delete deployed model association, Refresh
deployment status." Safety Features: "Before deletion, display: Endpoint Name, Model Name,
Traffic Percentage, Active Predictions (if available), Confirmation dialog."

**Approach we took.**
1. `8b40b0c`: two pure functions first: `traffic_split_after_undeploy` in `deployment_rules.py`
   (the reverse of `traffic_split_after_deploy`) and `predictions_by_model` in `deployment_rows.py`
   (sums Cloud Monitoring series per deployed model); 10 tests U1–U9, P1 (predictions).
2. `3863e6a`: `GET /api/endpoints/{endpoint_id}` in the new `backend/endpoints.py`, the reads in
   `vertex_deploy.py` (`endpoint_dict`, `prediction_series`), `google-cloud-monitoring` in
   `requirements.txt`, mock `prediction_counts`; 6 tests E1–E4, E11 and `endpoint_details` with no
   counts. The first real check on :8001 gave a 500 for an unknown ID (Problems) and was fixed
   in the same commit.
3. `3ea4e3d`: `DELETE /api/endpoints/{endpoint_id}/deployed-models/{deployed_model_id}` (undeploy,
   start-then-poll) and `DELETE /api/endpoints/{endpoint_id}` (delete an empty endpoint), both
   with `confirm_name`; `start_undeploy` and `delete_endpoint` in `vertex_deploy.py`; 8 tests
   E5–E10, E12, E13. Real checks on :8001 with an ID that doesn't exist only (404 / 404 / 400).
4. `d947774`: the Endpoint Management section: endpoint list (`EndpointTable.jsx`) built from the
   shared `GET /api/deployments`, and the details dialog (`EndpointDetails.jsx` +
   `EndpointModelsTable.jsx`), view only; `orDash` and `machineText` moved to `format.js`.
5. `a43239f`: Undeploy buttons, Delete endpoint button, the typed-name confirmation
   (`ConfirmDialog.jsx`), undeploy progress polled every 15 s and the status alerts
   (`EndpointActionStatus.jsx`); `formatSplit` in `format.js`.
6. Mock browser check (3 Nov, from the planning chat) and Rohit's real check (3 Nov, about
   22:00–23:20 IST): "Browser checks" and "What the real check showed" below,
   [6.4](#64-checks-i-ran-myself-cloud) items 38–41.
7. These notes (`6: dev notes`).

**Why this way, not another.**
| Choice | Used | Not used | Why |
|---|---|---|---|
| Undeploy vs delete (D1) | "Undeploy a model from an endpoint" and "Delete deployed model association" are **one** Vertex call: `undeploy_model` deletes the DeployedModel, which *is* the model–endpoint association (and it is what blocks deleting a model version). "Delete endpoint" is `delete_endpoint`, allowed only when no models remain | Two buttons for the same call | The PRD lists both, but Vertex has one operation for them; one button with both names in the notes is honest and simpler to explain |
| Active predictions (D2) | Cloud Monitoring metric `aiplatform.googleapis.com/prediction/online/prediction_count`, filtered by `resource.labels.endpoint_id`, summed per `deployed_model_id` over the last **60 minutes** (`PREDICTION_WINDOW_MINUTES`); a failed read → `None` → "Not available"; no data → 0 | The request-response BigQuery table | PRD: "Active Predictions (if available)". The metric exists for every endpoint, is free at this scale and needs no query; the BigQuery table exists only when logging is on and every read costs a query. It can lag a few minutes (the caption says so). **The real check showed it counts instances, not requests:** 5 requests of 3 iris rows → 15 |
| Split after undeploy (D3) | `traffic_split_after_undeploy(current_split, deployed_model_ids, removed_id)`: the models that stay share 100 in proportion to their current percents, with whole-number maths (`p * 100 // total`), then the leftover 1 at a time in order (same loop as the deploy rule); if every model that stays had 0% → equal shares; the last model → `{}` (no split sent); an unknown ID → `ValueError` | Asking the user for the new split; floats | "Vertex refuses to undeploy a model that still has traffic while other models stay (FAILED_PRECONDITION), so the new split for the models that stay is sent with the undeploy" (docstring; seen in Part 5 piece 7). "Whole-number maths on purpose, so float error can't lose a percent." U4: `{a: 53, b: 22, c: 25}` minus c → `{a: 71, b: 29}`, not the original 70 / 30: rounding down when deploying can't be undone exactly |
| Safety checks (D4) | The backend **re-reads the endpoint** from Vertex before acting (`load_endpoint`); only the IDs and the typed name come from the browser. Order: IDs digits only (400) → endpoint exists (404) → deployed model on it (404) / no models left for delete (409, Vertex never called) → typed `confirm_name` equals the endpoint's display name exactly, case-sensitive, no trimming (400) → Vertex; Vertex's `FailedPrecondition` → 409, other errors → 502. The dialog shows Endpoint Name, Endpoint ID, Model Name, Traffic %, Active Predictions and the traffic after undeploy, and the button stays disabled until the exact name is typed | Trusting the browser's copy of the endpoint; a plain "Are you sure?" | "The dialog asks for this too, but the backend checks it again so a wrong click or a direct API call can't delete anything" (`endpoints.py`). IDs go into resource names, so only digits. The 409 names the models still deployed ("an undeploy that is still running counts: wait and Refresh") |
| Reuse of Module 5 (D5) | The list is the shared `GET /api/deployments`, grouped per endpoint in the browser (`groupByEndpoint`); the details dialog loads its own endpoint (the 1c `PipelineDetails` pattern, `key` = endpoint ID); undeploy reuses start-then-poll and the existing `GET /api/deployments/operations/{endpoint_id}/{operation_id}` (undeploy operations have the same name shape); delete waits (`.result(timeout=120)`) | A second list route; waiting for the undeploy in the request | One list for both sections means the two screens always agree. An undeploy takes minutes, a delete of an empty endpoint seconds |
| Files (D6) | Backend: new `endpoints.py` (routes, mock mode, safety checks); `deployment_rules.py`, `deployment_rows.py`, `vertex_deploy.py` extended. Frontend: `EndpointManagement.jsx` (all data and actions, **206 lines accepted**, like `ModelDeployment.jsx` 209) + display-only `EndpointTable`, `EndpointModelsTable`, `ConfirmDialog` (only its own typed text), `EndpointActionStatus`, and `EndpointDetails` (loads its own endpoint); `orDash` and `machineText` moved to `format.js` (second section), `formatSplit` added there | One big section file | `CLAUDE.md` child-component and details-dialog rules. `formatSplit` is used by three files of one section, which bends the "two sections" rule on purpose instead of three copies |

Decisions D1–D6 were agreed in the planning chat on 3 Nov.

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `8b40b0c` | 6: traffic split after undeploy and prediction counts (pure) + tests | `backend/deployment_rules.py`, `backend/deployment_rows.py`, `backend/tests/test_deployment_rules.py`, `backend/tests/test_deployment_rows.py` | `traffic_split_after_undeploy`; `predictions_by_model`; U1–U9, P1 (predictions) | The maths fixed and hand-checked before any route |
| `3863e6a` | 6: endpoint details route with active predictions | `backend/endpoints.py`, `backend/vertex_deploy.py`, `backend/main.py`, `backend/mock_data.json`, `backend/requirements.txt`, `backend/tests/test_endpoints_api.py` | `check_id`, `load_endpoint`, `load_prediction_counts`, `endpoint_details`, `GET /api/endpoints/{id}`; `endpoint_dict` (low-level `get_endpoint`), `prediction_series`; router; `prediction_counts`; `google-cloud-monitoring>=2.22`; E1–E4, E11, no-counts test | Read-only first; checked on the real (empty) project |
| `3ea4e3d` | 6: undeploy and delete endpoint with backend safety checks | `backend/endpoints.py`, `backend/vertex_deploy.py`, `backend/tests/test_endpoints_api.py` | `check_confirmation`, `find_deployed_model`, `check_endpoint_empty`, the two DELETE routes; `start_undeploy`, `delete_endpoint`; E5–E10, E12, E13 | Every safety check tested before there is a button |
| `d947774` | 6: endpoint list and details dialog | `frontend/src/api.js`, `format.js`, `DeploymentTable.jsx`, `EndpointManagement.jsx`, `EndpointTable.jsx`, `EndpointDetails.jsx`, `EndpointModelsTable.jsx`, `StatusChip.jsx` | `getEndpointDetails`; `groupByEndpoint`; the list and the dialog; `orDash` / `machineText` moved | View only, so nothing can be removed by mistake while the screen is built |
| `a43239f` | 6: confirmation dialog, undeploy progress, delete endpoint | `frontend/src/api.js`, `format.js`, `EndpointManagement.jsx`, `EndpointDetails.jsx`, `EndpointModelsTable.jsx`, `ConfirmDialog.jsx`, `EndpointActionStatus.jsx` | `deleteJson`, `undeployModel`, `deleteEndpoint`; `formatSplit`; buttons, confirmation, polling, alerts | The destructive actions last, on top of a tested backend |

**Files created or changed.** New: `backend/endpoints.py`, `backend/tests/test_endpoints_api.py`,
`frontend/src/sections/EndpointTable.jsx`, `EndpointDetails.jsx`, `EndpointModelsTable.jsx`,
`ConfirmDialog.jsx`, `EndpointActionStatus.jsx`. Changed: `backend/deployment_rules.py`,
`deployment_rows.py`, `vertex_deploy.py` (docstring now covers Modules 5 and 6), `main.py`
(router), `mock_data.json` (`_prediction_counts_note`, `prediction_counts`), `requirements.txt`,
`tests/test_deployment_rules.py`, `tests/test_deployment_rows.py`, `frontend/src/api.js`,
`format.js`, `DeploymentTable.jsx` (helpers now imported), `StatusChip.jsx` (comment),
`EndpointManagement.jsx` (placeholder replaced). Sizes now: `deployment_rules.py` 184,
`deployment_rows.py` 163, `endpoints.py` 179, `vertex_deploy.py` 160, `test_deployment_rules.py`
163, `test_deployment_rows.py` 177, `test_endpoints_api.py` 118, `EndpointManagement.jsx` 206,
`EndpointTable.jsx` 62, `EndpointDetails.jsx` 121, `EndpointModelsTable.jsx` 69, `ConfirmDialog.jsx`
95, `EndpointActionStatus.jsx` 32, `DeploymentTable.jsx` 58, `api.js` 132, `format.js` 58.

**Data flow (list and details).** Endpoint Management opens → `loadEndpoints()` →
`getDeployments()` → `GET /api/deployments` (Module 5's route, unchanged) →
`groupByEndpoint(rows, endpoint_costs)` (one entry per endpoint in first-seen order; models = rows
with a `deployed_model_id`; status DEPLOYED / NO MODEL DEPLOYED; hourly cost from the matching
`endpoint_costs` entry) → `EndpointTable` → "Details" → `selectedEndpointId` →
`<EndpointDetails key={id}>` → `getEndpointDetails(id)` → `GET /api/endpoints/{id}` →
`get_endpoint`: `check_id` (400) → `load_endpoint` (mock: the `deployments` entry whose name ends
with `/<id>`; real: `vertex_deploy.endpoint_dict` = `EndpointServiceClient.get_endpoint` →
`MessageToDict`; `NotFound` → 404 "Endpoint not found: <id>", other → 502) →
`load_prediction_counts` (mock: `prediction_counts`; real: `predictions_by_model(prediction_series(…, 60))`;
any error → `None`) → `endpoint_details(endpoint, counts, prediction_pricing, now)` (rows from
`endpoint_to_rows`; each model gets `active_predictions` and `split_after_undeploy`; cost from
`endpoint_costs(rows)[0]`).

**Data flow (undeploy).** Undeploy on a row → `openConfirm('undeploy', details, model)` →
`ConfirmDialog` (typed name must match) → `handleConfirm` → `undeployModel(endpoint_id,
deployed_model_id, confirm_name)` → `DELETE /api/endpoints/{e}/deployed-models/{m}?confirm_name=…`
→ `undeploy_model`: `check_id` × 2 → `load_endpoint` → `find_deployed_model` (404) →
`check_confirmation` (400) → `traffic_split_after_undeploy` → mock: `mock-operation`; real:
`start_undeploy` (`undeploy_model(endpoint, deployed_model_id, traffic_split)`, returns at once;
`FailedPrecondition` → 409, other → 502) → both dialogs close, `pending` → every 15 s
`getDeploymentStatus(endpoint_id, operation_id)` → done: green "Undeployed … It no longer costs
money." + `loadEndpoints()`; error: red "Undeploy failed: …". A failed start stays inside the
confirmation dialog.

**Data flow (delete).** Delete endpoint (enabled only when `can_delete`) → `ConfirmDialog` →
`deleteEndpoint(endpoint_id, confirm_name)` → `DELETE /api/endpoints/{e}?confirm_name=…` →
`check_id` → `load_endpoint` → `check_endpoint_empty` (409) → `check_confirmation` (400) → mock:
nothing; real: `delete_endpoint` (waits up to 120 s) → green "Deleted endpoint <name>." +
`loadEndpoints()`.

`GET /api/endpoints/2222` in mock mode (abridged; `cost_so_far` depends on today's time):
```json
{"endpoint_name": "churn-endpoint", "endpoint_id": "2222", "region": "asia-south1",
 "create_time": "2026-11-03T05:00:00Z", "request_response_logging": false,
 "traffic_split": {"3001": 80, "3002": 20},
 "deployed_models": [
   {"deployed_model_id": "3001", "model_name": "churn-xgb", "model_version": "2",
    "traffic_percentage": 80, "active_predictions": 120, "split_after_undeploy": {"3002": 100}, "…": "…"},
   {"deployed_model_id": "3002", "model_name": "churn-xgb", "model_version": "1",
    "traffic_percentage": 20, "active_predictions": 0, "split_after_undeploy": {"3001": 100}, "…": "…"}],
 "can_delete": false, "predictions_available": true, "prediction_window_minutes": 60,
 "cost": {"endpoint_name": "churn-endpoint", "machine_types": "n1-standard-4, e2-standard-2",
          "replica_count": 3, "hourly_cost": 1.5045584, "daily_cost": 36.1094016,
          "monthly_cost": 1098.327632, "accelerator_cost_per_hour": 0.896, "price_known": true, "…": "…"}}
```
(Each deployed model also carries every Module 5 row field.) Undeploy response (E5):
```json
{"status": "UNDEPLOYING", "endpoint_id": "2222", "endpoint_name": "churn-endpoint",
 "deployed_model_id": "3002", "model_name": "churn-xgb", "model_version": "1",
 "operation_id": "mock-operation", "traffic_split": {"3001": 100}}
```
Delete response (E9): `{"deleted": true, "endpoint_id": "3333", "endpoint_name": "old-endpoint"}`.
Refusals: 409 `"Endpoint iris-endpoint still has 1 deployed model(s): iris-classifier v1; undeploy
them first (an undeploy that is still running counts: wait and Refresh)"`; 400 `"Confirmation: type
the endpoint name churn-endpoint exactly to confirm"`; 404 `"Deployed model 9999 is not on endpoint
churn-endpoint"`; 400 `"Not a valid endpoint ID"`. `prediction_series` returns one entry per
Monitoring time series, e.g. (P1's input) `[{"deployed_model_id": "3001", "values": [3, 5]},
{"deployed_model_id": "3001", "values": [2]}, {"deployed_model_id": "3002", "values": []}]` →
`predictions_by_model` → `{"3001": 10, "3002": 0}`.

**Key functions.**
| Name | File | What it does |
|---|---|---|
| `traffic_split_after_undeploy` | `backend/deployment_rules.py` | The split for the models that stay: proportional, whole-number, leftover in order, equal shares if all had 0%, `{}` for the last model |
| `predictions_by_model` | `backend/deployment_rows.py` | Monitoring series → `{deployed_model_id: sum}`; a model with no series is missing (the caller decides) |
| `endpoint_dict` | `backend/vertex_deploy.py` | `get_endpoint` on the low-level client → `MessageToDict` (same shape as `to_dict()`); `NotFound` raised at once |
| `prediction_series` | same | `MetricServiceClient.list_time_series` for `prediction_count` of one endpoint, last N minutes, view FULL |
| `start_undeploy`, `delete_endpoint` | same | `undeploy_model` with the new split, without waiting; `delete_endpoint(...).result(timeout=120)` |
| `check_id`, `load_endpoint`, `load_prediction_counts` | `backend/endpoints.py` | Digits-only IDs; the endpoint (404 / 502); the counts or `None` |
| `endpoint_details` | same | Pure: endpoint + counts + prices → the details JSON |
| `check_confirmation`, `find_deployed_model`, `check_endpoint_empty` | same | 400 wrong typed name; 404 model not on endpoint; 409 models still deployed |
| `get_endpoint`, `undeploy_model`, `delete_endpoint` | same | The three routes |
| `getEndpointDetails`, `deleteJson`, `undeployModel`, `deleteEndpoint` | `frontend/src/api.js` | The Module 6 calls; `confirm_name` via `URLSearchParams` |
| `groupByEndpoint`, `loadEndpoints`, `handleConfirm`, the polling `useEffect` | `sections/EndpointManagement.jsx` | List per endpoint; load; start undeploy / delete; poll every 15 s |
| `modelsText`, `ENDPOINT_COLUMNS` | `sections/EndpointTable.jsx` | "iris-classifier v1 (100%), …"; the 6 list columns + Details |
| `InfoLine`, `ModelsPart`, `DetailsContent` | `sections/EndpointDetails.jsx` | Summary lines, models table or "can be deleted", spinner / error |
| `MODEL_COLUMNS`, `predictionsText` | `sections/EndpointModelsTable.jsx` | 9 columns + Undeploy; `null` → "Not available" |
| `safetyFields` | `sections/ConfirmDialog.jsx` | The PRD safety fields for the dialog |
| `orDash`, `machineText`, `formatSplit` | `frontend/src/format.js` | "-" for empty; machine + GPU; `{"3001": 100}` → "3001: 100%" (or the empty text) |

**Tests & checks.** 9 unit tests U1–U9 (`test_deployment_rules.py`), 1 P1 (predictions)
(`test_deployment_rows.py`) and 14 mock-mode API tests E1–E13 + the no-counts test
(`test_endpoints_api.py`), each in
[6.1](#61-test-inventory); 196 tests in total pass (fresh output in [6.2](#62-real-outputs)). Lint
clean after every frontend piece, `vite build` OK. No test calls Google. Real checks on :8001 with
IDs that don't exist only ([6.2](#62-real-outputs)); Rohit's real check:
[6.4](#64-checks-i-ran-myself-cloud) items 38–41; see [6.3](#63-checks-per-part), row 6.

**Browser checks** (mock mode, from the planning chat, 3 Nov, after `a43239f`). List: iris
$0.0926, churn $1.5046, old $0.0000 per hour. churn details: $1.5046 / $36.1094 / $1,098.3276 per
hour / day / month, active predictions 120 / 0, Delete endpoint disabled with "Undeploy all models
first". Undeploy 3002 → "Traffic after undeploy: 3001: 100%"; `Churn-endpoint` (wrong case) keeps
the button disabled; confirmed → both dialogs closed, the blue progress box, green after the first
poll. iris: Delete endpoint disabled. old-endpoint: "No models deployed. This endpoint can be
deleted." → "Deleted endpoint old-endpoint.". A direct `DELETE` with the wrong case → 400, on iris
→ 409. Nothing changes in mock mode, so the list stays the same.

**What the real check showed** (Rohit, 3 Nov, about 22:00–23:20 IST, the portal in real mode and
his terminal; about $0.12; [6.4](#64-checks-i-ran-myself-cloud) items 38–41).
- **Setup** (with Module 5): `lgbm-iris` v1 → a new `iris-endpoint`, 5 predictions (each
  `[0, 1, 2]`), then `iris-classifier` v2 at 50% (the form showed "<LGBM_DEPLOYED_MODEL_ID>: 50%,
  this model: 50%"); dashboard $0.1851 / $4.4428 / $135.1353.
- **Active predictions:** `lgbm-iris` **15**, `iris-classifier` 0. 15 = 5 requests × 3
  instances: the metric counts **instances**, not requests (D2).
- **Delete endpoint** was disabled with two models ("Undeploy all models first").
- **Undeploy `lgbm-iris` (50%):** the dialog showed "Traffic after undeploy:
  <IRIS_DEPLOYED_MODEL_ID>: 100%"; Vertex accepted it (no FAILED_PRECONDITION, unlike the
  `gcloud` try in Part 5 piece 7); green "Undeployed lgbm-iris v1 from iris-endpoint"; cost
  $0.1851 → $0.0926/h; list "iris-classifier v2 (100%)".
- **Undeploy the last model** `iris-classifier`: the dialog showed "none (this is the last
  model)"; green; status NO MODEL DEPLOYED, $0.0000.
- **Delete endpoint:** "Deleted endpoint iris-endpoint."; `gcloud ai endpoints list
  --region=asia-south1` → "Listed 0 items.".

**Problems we hit & fixes.**
- **500 for an unknown endpoint.** The first real check on :8001 (`/api/endpoints/123`) gave 500:
  `aiplatform.Endpoint(endpoint_name=…)` loads lazily, so `to_dict()` returned only
  `{"name": …}` without raising `NotFound`, and `endpoint_to_rows` failed with `KeyError:
  'displayName'`. Fix (in `3863e6a`): `endpoint_dict` calls the low-level `get_endpoint`, which
  raises `NotFound` at once, and converts with the same `MessageToDict` the SDK uses → 404
  "Endpoint not found: 123".
- **Checking Monitoring access.** The `cloudresourcemanager` `testIamPermissions` route is not
  enabled in the company project, so Rohit checked access with a direct Cloud Monitoring
  `timeSeries` read instead (answer `{"unit": "1"}`).
- **Prediction count = instances.** 5 requests showed 15 (3 rows each); recorded in D2 and the
  cheat sheet; the count is shown as Monitoring gives it, not divided.
- Stopping the temporary uvicorn with `pkill -f` also matched the shell running the command; the
  later checks stopped it by its saved PID.
- The build command `npx --prefix frontend vite build` from the repo root can't find
  `index.html`; `npx --prefix frontend vite build frontend --outDir …` (root = `frontend`) works.
- `EndpointManagement.jsx` is 206 lines: all of it is state and actions (nothing display-only
  left to move), accepted like `ModelDeployment.jsx` 209.

**Cost.** Building and testing Part 6 cost nothing (mock mode, unit tests, free reads; Cloud
Monitoring reads are free at this scale). Rohit's real check: two e2-standard-2 replicas for part
of the session, then one, then none: **about $0.12**.

**Link to other parts.** Uses Part 5 (`endpoint_to_rows`, `endpoint_costs`, `GET /api/deployments`,
`endpoint_client`, the operation poll route, start-then-poll, `traffic_split_after_deploy`'s loop),
1c (details dialog that loads its own item, `key` = ID), 1a/1b (Refresh, columns array), 2b
(`formatCost`), the `StatusChip`, and the route patterns (mock first, Google calls in their own file,
temporary uvicorn :8001). Closes Part 5's open point: the clean-up now runs in the portal in the
right order (split for the models that stay, delete only when empty).

**Demo script.** In **mock mode**: Portal → Endpoint Management. Show the list (three endpoints,
churn "churn-xgb v2 (80%), churn-xgb v1 (20%)"), open churn: cost, split, active predictions 120 /
0, Delete disabled. Undeploy v1 (3002): the safety table, "Traffic after undeploy: 3001: 100%", type
`Churn-endpoint` (button stays off), then `churn-endpoint` → blue progress, green. Open
old-endpoint → Delete → "Deleted endpoint old-endpoint.". Lines to say: "the backend re-reads the
endpoint and checks the typed name again"; "Vertex refuses to undeploy a model with traffic, so the
new split is sent with it"; "active predictions come from Cloud Monitoring; if it can't be read we
say Not available, not 0". Terminal:
```bash
curl -s http://localhost:8000/api/endpoints/2222 | .venv/bin/python -m json.tool
curl -s -X DELETE "http://localhost:8000/api/endpoints/1111?confirm_name=iris-endpoint"   # mock: 409, models remain
.venv/bin/pytest backend/tests/test_endpoints_api.py -q    # 14 passed
gcloud ai endpoints list --region=asia-south1               # Rohit runs gcloud; 0 after a session
```

**Be ready to answer.**
- *What is the difference between undeploy and delete deployed model association?* None in Vertex: undeploying deletes the DeployedModel, which is the association between the model and the endpoint. Deleting the endpoint is a separate call, allowed only once no models remain.
- *How do you undeploy a model that still gets traffic?* I send the new split for the models that stay with the undeploy: their current shares scaled up to 100 with whole numbers, leftover percent in order. Vertex refuses otherwise. The last model needs no split.
- *Where do active predictions come from?* Cloud Monitoring's `prediction_count` for the last 60 minutes, per deployed model. It's free and needs no logging. It counts instances, so 5 requests of 3 rows show 15. If Monitoring can't be read the screen says "Not available", never 0.
- *What stops someone deleting the wrong thing?* The dialog shows the endpoint, model, traffic and predictions, and the button stays off until the exact endpoint name is typed. The backend re-reads the endpoint from Vertex and checks the typed name again, so a direct API call can't skip it; delete is refused while models remain.
- *Did you try it for real?* Yes, on 3 Nov: two models at 50 / 50, active predictions 15 and 0, undeployed one (the other got 100%), then the last one, then deleted the endpoint; `gcloud` listed 0 endpoints; about $0.12.

---

### Part 7: Final deliverables
**Status of this section.** Complete: pieces 1–5 (code, docs, 197 tests pass), the local CI run
(4 Nov) and Rohit's real container check (4 Nov ~13:20).

**Goal.** PRD Deliverables 3–7: "3. Infrastructure/configuration documentation", "4. Deployment
instructions", "5. README with setup and usage guide", "6. Sample configuration files", "7. Unit
tests for core backend functionality". Part 7 adds no module features.

**Approach we took.**
1. `6390423`: FastAPI serves the built React app (`frontend/dist`) at `/`, and
   `tests/test_mock_mode.py` proves mock mode needs no Google credentials.
2. `747dd48`: `Dockerfile` (two stages, port 8080) and `.dockerignore`; `config.mock.yaml` added to
   `.gitignore`.
3. `88c0e7a`: `.gitlab-ci.yml` (frontend lint + build, mock-mode pytest, no credentials). The same
   commands were run locally in a scratchpad copy of `88c0e7a` (6.4 item 44).
4. `993a231`: `DEPLOYMENT.md` (infrastructure, IAM, configuration, ADC, local run, container,
   Cloud Run, CI, costs). `7cba84d`: optional `MLOPS_CONFIG` path in `config.py` and three
   DEPLOYMENT.md fixes (Cloud Run secret mount, billing export wording, Monitoring role).
5. `fa169e1`: `README.md` replaces GitLab's starter text; `35d664b`: README wording (Method 1
   frameworks, SDK example comment).
6. Rohit's real check (4 Nov ~13:20): `docker build`, mock and real container runs (6.4 items 42–43).
7. These notes (`7: dev notes`).

**Why this way, not another.**
| Choice | Used | Not used | Why |
|---|---|---|---|
| Serving the app (D1) | `app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True))` as the **last** line of `main.py`, only `if FRONTEND_DIST.is_dir()` | nginx in front; a catch-all route returning `index.html` | Routes registered first win, so `/api/...` and `/docs` still answer; `html=True` serves `index.html` at `/`; no fallback is needed because the app has no router; without a build (Vite dev on :5173, pytest) nothing changes |
| Image (D2) | Two stages: `node:22-slim` runs `npm ci` + `npm run build`; `python:3.11-slim` installs `backend/requirements.txt`, copies `backend/` and `frontend/dist`; non-root user **UID 1000**; `config.yaml` and ADC **mounted at run time** (read-only); `.dockerignore` keeps `config.yaml`, `config.*.yaml`, `.env`, `*-key.json` out | One stage with Node in the final image; config or keys baked in | Node is only needed to build; the same image runs mock or real by swapping the mounted file. UID 1000 matches the laptop user, so a mounted ADC file with 600 permissions stays readable. No blanket `*.json` rule: `mock_data.json` and `package*.json` are needed |
| CI (D3) | GitLab CI in **mock mode with no credentials**: `config.yaml` made from `config.example.yaml` with `sed`, checked with `grep -q`; `frontend` and `backend-tests` jobs, `needs: []`; no Docker build | GCP variables or a key in CI; Docker-in-Docker | CI must never hold credentials; mock mode covers every route. A Docker build would need Docker-in-Docker on the runner |
| Runner (D4) | First planned: commit the file and run the identical commands locally, because no runners were visible (Krupa was asked about a group runner; a laptop project runner was rejected: install, sudo and a machine that sleeps). Then found the instance runners were only switched off for the project; switched on in Settings → CI/CD → Runners (2 shared Docker-executor runners) → pipeline #6535 on `c0ac495` passed | A project runner on the laptop | The company's shared runners need no install and no tags; the local run (6.4 item 44) stays as a check anyone can repeat |
| Mock mode without ADC (D5) | Nothing asks for credentials in mock mode: `aiplatform.init` only stores settings, and every other client is created inside a function that mock mode never reaches; proven by `test_mock_mode.py` (`google.auth.default` raises) and the no-ADC pytest run | Trusting it without a test | CI and the mock container have no credentials at all; the test fails loudly if a real call slips in |
| Cloud Run config (D6) | Optional `MLOPS_CONFIG` env var in `config.py` (default: repo-root `config.yaml`); DEPLOYMENT.md mounts the Secret Manager secret at `/secrets/config.yaml` | Mounting the secret at `/app/config.yaml` | A Cloud Run secret volume replaces the whole folder it is mounted into, so `/app/config.yaml` would hide `/app/backend`. Documented only, not deployed |

**Alternatives we did not use.** A separate frontend container or nginx (two services for one
user); docker-compose (one container is enough); building the image in CI (Docker-in-Docker);
deploying to Cloud Run for the demo (it would run 24/7 with rights to deploy and delete endpoints;
documented instead); `.env` files for settings (everything stays in `config.yaml`).

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `6390423` | 7: FastAPI serves the built frontend; test that mock mode needs no Google credentials | `backend/main.py`, `backend/tests/test_mock_mode.py` | `StaticFiles` mount (last, only with a build); CORS comment covers dev and container; M1 | The container needs it; checked on :8001 before any Dockerfile |
| `747dd48` | 7: Dockerfile (built frontend + API on port 8080, config and credentials mounted at run time) | `Dockerfile`, `.dockerignore`, `.gitignore` | Two-stage image; ignore list; `config.mock.yaml` git-ignored | The image on its own, so Rohit could build it |
| `88c0e7a` | 7: GitLab CI: frontend lint + build and mock-mode pytest, no GCP credentials | `.gitlab-ci.yml` | Two jobs, mock config, `needs: []` | CI separate from the image (no Docker in CI) |
| `993a231` | 7: DEPLOYMENT.md (infrastructure, configuration, credentials, container, Cloud Run, CI) | `DEPLOYMENT.md` | Nine sections, placeholders only | Deliverables 3 and 4 |
| `7cba84d` | 7: optional MLOPS_CONFIG path for Cloud Run; DEPLOYMENT.md fixes (secret mount, billing export, Monitoring role) | `backend/config.py`, `DEPLOYMENT.md` | `CONFIG_PATH` from `MLOPS_CONFIG` or the default; secret at `/secrets/config.yaml` | Review found the secret-mount problem |
| `fa169e1` | 7: README with setup and usage guide (replaces the GitLab starter) | `README.md`, `DEPLOYMENT.md` | 12 sections; one DEPLOYMENT.md sentence | Deliverables 5 and 6 |
| `35d664b` | 7: README: Method 1 framework wording and SDK example comment | `README.md` | Seven frameworks listed, two served by Method 1; the example `log_warning` line marked | Accuracy |

**Files created or changed.** New: `Dockerfile`, `.dockerignore`, `.gitlab-ci.yml`, `DEPLOYMENT.md`,
`backend/tests/test_mock_mode.py` (42 lines). Changed: `backend/main.py` (mount + imports + comment),
`backend/config.py` (`import os`, `CONFIG_PATH`), `.gitignore` (`config.mock.yaml`), `README.md`
(starter replaced, 233 lines). `DEPLOYMENT.md` is about 315 lines.

**Problems we hit & fixes.**
- **Unquoted YAML colon.** The first `.gitlab-ci.yml` had `sed 's/^use_mock_data: false/…'` and
  `grep -q '^use_mock_data: true'` as plain list items; YAML read the `: ` as a key ("mapping values
  are not allowed here", line 40). The check and the commit had been chained in one command, so the
  broken file was committed. Fix: both lines in double quotes, amended into `88c0e7a` before any
  push (Rohit allowed the amend once). Rule since then: never chain a check and a commit.
- **`rm -rf` denied.** Creating and removing the throwaway copy in `/tmp/ci-check` was refused by
  the permission list (`rm -rf` is denied). The local CI run used a new, empty folder in Claude
  Code's scratchpad instead (`ci-check-1`, left in place), one command per call.
- Stopping the temporary :8001 server with `pkill -f` also matched the shell running it (same as in
  Part 6); the server was stopped and checked.

**Cost.** Nothing: the container and CI checks run in mock mode or read-only, and the real container
run made only free list calls.

**Link to other parts.** Uses every module's mock route (M1), 0a's `setup.sh` and
`config.example.yaml` (DEPLOYMENT.md sections 2–3), 0b's `main.py` and Vite proxy, 0e's checks (the
same commands as CI), 0g's GitLab remote (shared runners switched on in Part 7).

**Demo script.** Terminal:
```bash
docker build -t mlops-portal .                                   # Rohit runs docker (sudo may be needed)
docker run --rm -p 127.0.0.1:8080:8080 -v "$PWD/config.mock.yaml:/app/config.yaml:ro" mlops-portal
curl -s http://localhost:8080/api/health                         # use_mock_data true
.venv/bin/pytest backend/tests/test_mock_mode.py -q              # 1 passed, no credentials needed
```
Lines to say: "one container, frontend and API on one port; config and credentials are mounted, never
baked in"; "CI runs in mock mode with no credentials, and a test makes any Google login fail".

**Be ready to answer.**
- *Where are the credentials in the container?* Not in it. Locally the ADC file is mounted read-only and `GOOGLE_APPLICATION_CREDENTIALS` points at it; on Cloud Run the service's attached service account is used.
- *Why does CI not deploy or build the image?* CI holds no credentials on purpose, and building an image needs Docker-in-Docker on the runner. The image was built and run by hand.
- *Does CI really run?* Yes: on the company's shared GitLab runners; pipeline #6535 passed both jobs (backend-tests "197 passed" with no credentials, 1 min 17 s). The same commands also passed locally in a clean copy of the commit.
- *How do you know mock mode never calls Google?* `test_mock_mode.py` makes `google.auth.default` raise and calls 10 routes; all answer 200.

---

### Part 8a: Fixes from the 6 Nov audit
**Status of this section.** Code and text pieces complete (nine commits, 220 tests pass, lint clean,
real-mode curl checks on 6 Nov, GitLab pipeline #6617 on `30e65c3` passed). Rohit's two cloud checks
passed on 6 Nov: `docker build` + `ls /app/serving` for piece 1, and the `bq` dry run of the new
`project.id` filter (6.4 items 48–49).

**Goal.** On 6 Nov Claude audited the whole repo read-only for hardcoded values, fixed or fake outputs
and redundancy, to prepare for the panel on 16 Nov. Rohit approved part of the fix list; 8a is exactly
that part, nothing more. Not approved, so not done: rewriting Git history, changing the pickle
denylist, making Region read-only, trend date inputs, a config key check, splitting
`requirements.txt`, and the duplicate-helper refactors (see the limitations in section 7).

**Approach we took.** Nine small pieces, one commit each with the prefix `8a:`. After every piece:
`.venv/bin/pytest backend sdk -q` and `npm --prefix frontend run lint`. Nothing was pushed.

**Why this way, not another.**
| Decision | What we did | Not chosen | Why |
|---|---|---|---|
| Docker image (D1) | `COPY serving/ serving/` in the `Dockerfile`; `serving/` removed from `.dockerignore` | Moving `server.py` into `backend/` | `custom_image.SERVER_FILE` reads `<repo>/serving/server.py` when it builds the context for Cloud Build (test CI3 pins it). From reading the code, a Method 2 build inside the container would have failed with a misleading "Upload to Cloud Storage failed" (the context is built inside the upload step); mock mode returns before that step, so no test could notice. Not run with Docker yet |
| Mock mode visible (D2) | A "MOCK DATA" chip in the top bar when `/api/health` says `use_mock_data` is true | A banner, or a note in each section | One place, always on screen, and the backend already sent the flag; sample numbers can't be taken for real ones |
| Bad Job ID (D3) | `get_pipeline_details` catches `InvalidArgument` as well as `NotFound` → the same 404 | A new error text | Vertex says `NotFound` for a deleted run but `InvalidArgument` for a badly written ID (real: the word `JOB_ID` gave a 502 before, 404 now), and mock mode already answered 404 |
| Billing project (D4) | `AND project.id = @project_id` in `BILLING_QUERY`, new STRING parameter | Formatting the project into the SQL | A billing export can hold several projects (an organisation-wide table); a parameter keeps the "all values are parameters" rule. The test fakes the BigQuery client and checks the SQL and every parameter |
| Upload cap (D5) | `model_files.read_capped(file, max_bytes)` reads at most limit + 1 bytes; both routes use it with the existing limits (100 MB model, 1 MB predictor, 100 KB requirements) | A new limit, or a middleware | One byte over is enough for the existing size checks to answer 400, and the rest of the file is never read into memory; the messages and limits are unchanged |
| Zero actual cost (D6) | `compare_costs` returns `percent_error` None when the actual cost is 0; the difference is still given | Raising an error | Dividing by 0 would crash the route (e.g. a run fully covered by credits); the screen already shows "Not available" for None |
| Swallowed error (D7) | `load_prediction_counts` prints the error to stderr and still returns None | A logging setup | Same screen as before ("Not available"), but the cause shows in the terminal; `print(..., file=sys.stderr)` is the simplest thing to explain |
| Test prices (D8) | `test_costs_api.py` sets `settings["pricing"]` to `test_costs.TEST_PRICING` in its autouse fixture | Leaving the real config prices | The numbers no longer change if `config.yaml` pricing is edited; proved by running the 14 tests with the run fee changed to 9.99 (14 passed) |
| Text (D9) | README says "200+ tests"; the Low confidence caption says "A machine, GPU or disk price is missing"; "piece N" wording removed from four docstrings | Keeping an exact count | An exact number goes stale at every test |

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `0c7a203` | 8a: include serving/ in the Docker image | `Dockerfile`, `.dockerignore` | `COPY serving/ serving/`; `serving/` no longer ignored | Container only |
| `059c1b5` | 8a: MOCK DATA chip in the top bar | `frontend/src/App.jsx` | `TopBar` takes `isMock` and shows an MUI `Chip` | Frontend only |
| `e6e2c45` | 8a: a badly written Job ID gives 404 | `backend/pipelines.py`, `backend/tests/test_pipelines.py` | `except (NotFound, InvalidArgument)`; test P11 | One route |
| `8ef47f5` | 8a: billing query only counts the portal's own project | `backend/billing.py`, `backend/tests/test_billing.py` | `project.id = @project_id`, new parameter; test B13 | One query |
| `83f9f23` | 8a: read uploads with a size cap | `backend/model_files.py`, `models.py`, `custom_models.py`, two test files | `read_capped`; tests MF11, CA10 | Both upload routes share it |
| `787b626` | 8a: compare_costs gives no percent error when the actual cost is 0 | `backend/costs.py`, `backend/tests/test_costs.py` | `percent_error` None for 0; test C15 | One function |
| `80378de` | 8a: print the swallowed Cloud Monitoring error | `backend/endpoints.py`, `backend/tests/test_endpoints_api.py` | stderr line; test E14 | One function |
| `d35ddf0` | 8a: cost API tests pin the agreed pricing | `backend/tests/test_costs_api.py` | one fixture line | Tests only |
| `bb5686b` | 8a: text fixes | `README.md`, four backend docstrings, `CostBreakdown.jsx` | wording only | No behaviour change |

**Files created or changed.** No new file. Line counts after the pieces: `billing.py` 226, `costs.py` 234,
`models.py` 230, `custom_models.py` 218, `pipelines.py` 252, `endpoints.py` 182, `model_files.py` 141
(the files already over ~200 lines were over it before; see their limitation rows).

**What each new test pins down.**
| Test | Function | Behaviour |
|---|---|---|
| P11 (pipelines) | `get_pipeline_details` | `NotFound` and `InvalidArgument` from Vertex both become HTTP 404 (run twice, once per error) |
| B13 | `query_billing_rows` | A fake BigQuery client sees `project.id = @project_id` in the SQL and exactly the parameters project_id, run_id, from_date, to_date; the client is made for that project; the time is turned into text |
| MF11 | `read_capped` | 1000 bytes with a limit of 10 → 11 bytes read and the file position is 11; a file over 100 MB is rejected by `check_size` |
| CA10 | `POST /api/models/custom` | A predictor of about 1.2 MB → 400 "predictor.py is larger than 1 MB" |
| C15 | `compare_costs` | Actual cost 0 → difference 0.0708, `percent_error` None |
| E14 | `load_prediction_counts` | A broken Monitoring read returns None and the message reaches stderr |

**Tests & checks.** P11 (pipelines), B13, MF11, CA10, C15, E14 ([6.1](#61-test-inventory)); fresh pytest
(220 passed) and lint in [6.2](#62-real-outputs); real-mode curl checks and Rohit's cloud checks in 6.4
items 48–49; see [6.3 Checks per part](#63-checks-per-part), row 8a.

**Problems we hit & fixes.**
- P11 is one function with two cases, so pytest counts 220 tests for 219 test functions. The inventory says both.
- `npm run build` (run once to check the chip) wrote `frontend/dist`. It is git-ignored; once uvicorn restarts, the backend serves it at `/` as in the container, which is harmless on :8000.
- A first read-only `bq ls` for the billing export looked in the wrong project: the company project has no billing export (the owner confirmed on 28 Oct) and the trial project does. That is why real-mode Cost Analysis with the company profile shows only the estimate (item 48).

**Cost.** Nothing: the tests use fakes and the curl checks were free reads.

**Link to other parts.** Touches Part 7 (image), 1c (details route), 2a / 2b (compare, billing query),
4a / 4b (uploads), 6 (prediction counts) and 0b (top bar); it closes most of the "fixed or fake output"
findings of the audit, and shrinks two rows of [6.5 Test gaps](#65-test-gaps).

**Demo script.** Mock mode: start the backend with `use_mock_data: true` → the orange MOCK DATA chip
sits next to the project text. Real mode: no chip. `curl -s localhost:8000/api/pipelines/JOB_ID` → 404
"Pipeline run not found: JOB_ID".

**Be ready to answer.**
- *Is the data on screen real?* A MOCK DATA chip is shown whenever the backend runs on `mock_data.json`; without it the numbers come from Vertex AI and BigQuery.
- *Does Method 2 work inside the container?* The image now contains `serving/server.py` (checked with `docker run --rm --entrypoint ls mlops-portal /app/serving`, 6 Nov, 6.4 item 49), which is the file the build reads. A full build inside the container has not been run (it is a real Cloud Build), and CI has no Docker.
- *What if someone uploads a 5 GB file?* The route reads at most limit + 1 bytes, so it answers 400 "larger than 100 MB" without loading the file.
- *What if the actual cost is 0?* The difference is shown and the percentage says "Not available" instead of crashing.
- *Why does the cost screen show only an estimate on the company project?* The company has no billing export (confirmed 28 Oct); Approach 2 is the PRD's answer for that case, and the trial project's export showed +64.9% against the estimate.
- *Why does the billing query filter by project?* An export can hold several projects; without the filter another project's Vertex AI cost could be added to a run's total.

---

### Part 9: PoC feedback from Rakesh (run database, cost per pipeline, cost proof)
**Status of this section.** Complete. Code and doc pieces `d8d999a` … `37bbfbc`, the same-second fix `78cce68`
(13 Nov), 237 tests pass, lint clean, real-mode curl and browser checks on 12 and 13 Nov. Pushed to GitLab on 13 Nov.
Rohit's 30 new pipeline runs are done (13 Nov, 6.4 item 50): 35 stored runs, 7 pipelines × 5. `docs/COST_PROOF.md` filled in
on 13 Nov (`f0601f2`): every price matches Google's Mumbai list price. 9c's SY7 and SY8 check consistency; SY10 (`b258bf8`, 13 Nov) checks the stored cost of
the COST_PROOF run against its hand-worked value (see "What each new test pins down").

**Goal.** Rakesh reviewed the PoC on 12 Nov (panel demo Wed 18 Nov, code freeze Sun 15 Nov) and asked for:
1. no Vertex AI call on every refresh: store runs in a local database, read from it, page through many runs;
2. more data: 6–7 pipelines with 5–6 runs each;
3. cost per pipeline (total per pipeline) as well as per run;
4. proof for the prices in the estimate (Google Cloud pricing calculator).

**Approach we took.** Four pieces in order, one commit each: 9a (more pipelines), 9b (database +
paging), 9c (cost per pipeline), 9d (cost proof doc). A plan was agreed first (Step 0, no code).
After every piece: `.venv/bin/pytest`, `npm run lint`, curl on the read-only routes on :8000.
Rohit submits the pipeline runs himself; Claude Code ran no gcloud / bq / gsutil and submitted nothing.

**Why this way, not another.**
| Decision | What we did | Not chosen | Why |
|---|---|---|---|
| D1 One pipeline file, many names (9a) | `--name` on `sample_pipeline.py`: display name, Job ID, compiled file `pipelines/<name>.json`, billing label `pipeline` = name without `-pipeline`, and a `pipeline_name` pipeline parameter for the SDK logger | Six copies of the pipeline file | Same three steps, so one file; the label keeps billing's cost-per-pipeline grouping right, and the default name gives the old label `sample-training` |
| D2 Own Job ID and compiled file per name (9a) | `job_id=f"{name}-{time}"`; one JSON per name | Vertex's default Job ID, one shared JSON | Found while planning batches of 4: Vertex's default ID is template name + second, so two runs in the same second clash, and parallel runs would overwrite one shared compiled file |
| D3 SQLite with the standard library (9b) | `sqlite3`, one table `runs`, plain functions in `run_store.py` that take an open connection | An ORM, PostgreSQL, a JSON file | No new package; plain SQL is easy to explain; a connection argument lets tests use a temp file and mock mode an in-memory database |
| D4 One column per dashboard field, labels and details as JSON text (9b) | 13 columns from `job_to_dict`, `labels_json`, `details_json`, `estimated_cost`, `cost_confidence`, `saved_at` | One JSON blob per run | Filters and sort need real columns (`pipeline_name`, `status`, `create_time`); labels and the steps are nested dicts |
| D5 Filters, sort and paging in SQL (9b) | `where_clause` builds `WHERE … LIKE ? / = ? / >= ?` with parameters; `ORDER BY create_time ASC|DESC LIMIT ? OFFSET ?` | Keep filtering in the browser | With paging the browser only has one page, so a browser filter would search only that page |
| D6 New routes, old ones kept (9b) | `GET /api/pipeline-runs` (rows + total), `POST /api/pipeline-runs/refresh`; `GET /api/pipelines` still a plain list (now from the database) | Change `/api/pipelines` to return a page | The Cost Analysis and Log Viewer run pickers need every run, and existing tests and mock mode expect a list |
| D7 Refresh asks only for new and unfinished runs (9b) | One `PipelineJob.list(filter='create_time>="<newest stored>"')` (`>` until `78cce68`, see the follow-up below), then `PipelineJob.get` + `CustomJob.get` per step for each new run and each stored run not in SUCCEEDED / FAILED / CANCELLED; a stored-ID check as a safety net | Re-fetch everything on Refresh | A finished run never changes; real result: second Refresh = 1 call (6.2) |
| D8 Store the details too (9b) | `details_json` = `job_details_to_dict`; `get_pipeline_details` returns it for a finished run | Store only the row | Refresh fetches the steps anyway (for cost), so the details dialog and the per-run cost of finished runs also need no Vertex call. Unfinished or unknown runs are still asked live |
| D9 Count every Vertex call (9b) | `note_vertex_call` adds 1 to `VERTEX_CALLS` and prints `[Vertex AI call #N] …`; Refresh returns `vertex_calls` and the dashboard shows it | A logging setup | The proof Rakesh asked for, visible in the uvicorn terminal and on screen |
| D10 Mock mode in memory (9b) | `open_runs_db()` in mock mode = `":memory:"` filled from `mock_data.json`; Refresh returns zeros | Separate mock code for paging | The same SQL runs in both modes; the file is never touched (test SY6) |
| D11 Cost saved with the run (9c) | `save_with_cost` calls the unchanged `costs.estimate_run_cost`; `cost_per_pipeline` = one `GROUP BY pipeline_name` query with COUNT, SUM, AVG | Work it out in the browser from all per-run costs | One SQL query, no Vertex call, works without a billing export; runs with no estimate are counted and the page warns |
| D12 Proof as a fill-in doc (9d) | `docs/COST_PROOF.md`: every price key with file:line, the real formula, blanks for calculator prices, one real run worked by hand | Look prices up and write them in | Rakesh wants Rohit to show the calculator; inventing or looking up prices was not allowed. The template follows the real formula (per step, plus disk, plus fee), not one "price × runtime" |

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `d8d999a` | 9a: --name option to submit the sample pipeline under different names | `pipelines/sample_pipeline.py`, `README.md` | `--name`, `name_from_args`, `pipeline_name` step input, own Job ID / compiled file / label | Runs take time, so first |
| `794f17e` | 9b: local SQLite run database with paging; Refresh fetches only new and unfinished runs | new `backend/run_store.py`, `backend/run_sync.py`, `frontend/src/sections/PipelineTable.jsx`, two test files; changed `pipelines.py`, `config.py`, `conftest.py`, `costs.py`, `main.py`, `config.example.yaml`, `.gitignore`, `api.js`, `PipelineDashboard.jsx` | Database, routes, call counter, paging UI | The core change |
| `16bb666` | 9c: estimated cost per pipeline from the run database | `run_store.py`, `run_sync.py`, two test files, `api.js`, `CostAnalysis.jsx`, new `CostPerPipeline.jsx` | Cost column filled, new route and table | Needs 9b's table |
| `37bbfbc` | 9d: cost proof template | new `docs/COST_PROOF.md` | Doc only | No code |

**Files created or changed.** Line counts after Part 9: `run_store.py` 147, `run_sync.py` 113,
`pipelines.py` 271 (252 before; already over ~200), `sample_pipeline.py` 276 (245 before),
`PipelineDashboard.jsx` 144 (187 before: the table moved to `PipelineTable.jsx` 69, filtering moved
to SQL), `CostAnalysis.jsx` 102, `CostPerPipeline.jsx` 78, `test_run_store.py` 102, `test_run_sync.py` 151.

**Data flow.**
```
Page load / page change / filter (no Vertex AI)
  PipelineDashboard useEffect → buildQuery → api.getPipelineRuns
    → GET /api/pipeline-runs?page=0&page_size=10&search=&status=ALL&from_time=&to_time=&newest_first=true
    → run_sync.get_pipeline_runs → open_runs_db → run_store.count_runs + run_store.list_runs
    ← {"runs": [ {same 14 fields as before} ], "total": 35, "page": 0, "page_size": 10}
  → PipelineTable + TablePagination ("1–10 of 35")

Refresh click
  handleRefresh → api.refreshPipelineRuns → POST /api/pipeline-runs/refresh
    → run_sync.refresh_runs → sync_runs:
        run_store.get_unfinished_job_ids, count_runs
        new_job_ids → PipelineJob.list(filter='create_time>="<newest>"')       (1 call)
        for each new + unfinished: fetch_and_save
            pipelines.fetch_pipeline_job → PipelineJob.get                      (1 call)
            pipelines.job_details_to_dict → CustomJob.get per step              (1 call per step)
            save_with_cost → costs.estimate_run_cost → run_store.save_run
    ← {"new_runs": 0, "updated_runs": 0, "skipped_finished": 5, "vertex_calls": 1}
  → green line on the dashboard, then the current page reloads

Cost per pipeline (no Vertex AI)
  CostAnalysis useEffect → api.getCostPerPipeline → GET /api/cost-per-pipeline
    → run_sync.get_cost_per_pipeline → run_store.cost_per_pipeline
    ← {"currency": "USD", "pipelines": [{"pipeline_name": …, "runs": 5, "runs_without_estimate": 0,
                                          "total_cost": 0.35576578, "average_cost": 0.07115316}]}
```

**Key functions (run_store.py).**
| Function | What it does |
|---|---|
| `open_store(path)` | Connects, sets `row_factory = sqlite3.Row`, `CREATE TABLE IF NOT EXISTS runs` |
| `save_run(connection, run, details, estimated_cost=None, cost_confidence=None)` | `INSERT OR REPLACE` with `:named` parameters; `job_id` is the primary key, so a run is stored once |
| `where_clause(search, status, from_time, to_time)` | `WHERE` text + `?` values; `''` / `'ALL'` = no filter; ISO UTC times compare as text |
| `row_to_run(row)` | Row → the same dict the dashboard got before Part 9 (`labels` back to a dict) |
| `list_runs(connection, filters, limit, offset=0, newest_first=True)` | One page; only the fixed word `ASC` / `DESC` goes into the SQL; `limit=-1` = all (run pickers) |
| `count_runs(connection, filters)` | `COUNT(*)` with the same filters |
| `get_unfinished_job_ids(connection)` | Runs not in `FINISHED_STATUSES` (moved here from `costs.py`, which imports it) |
| `newest_create_time(connection)` | `MAX(create_time)`, None when empty |
| `cost_per_pipeline(connection)` (9c) | `GROUP BY pipeline_name`: runs, runs without estimate, `SUM`, `AVG`, most expensive first |
| `get_details(connection, job_id)` | Stored details or None |

**Real-data check (12 Nov, company project, 5 existing runs).**
- Empty database: `GET /api/pipeline-runs` → `{"runs":[],"total":0}`, 0 Vertex calls.
- First Refresh: `new_runs 5`, **19 calls** (1 list + 5 run gets + 13 custom-job gets: the save-model step of the two FAILED runs never ran, so it has no custom job).
- Pages of size 2 (3 pages), status FAILED (2), search `SAMPLE` oldest first, the run picker list, details and cost of a finished run: **0 calls** (counter stayed at 19).
- Second Refresh: **1 call**, `PipelineJob.list filter=create_time>"2026-10-31T07:25:41.931419Z"` → 0 new, 0 updated, 5 finished skipped. Vertex accepted the fractional-second filter.
- 9c: the database had been filled in 9b without estimates, so `runs_without_estimate` was 5; after deleting the local `runs.db` and one Refresh (19 calls) each stored estimate equalled `/api/costs/<JOB_ID>` exactly, total 0.35576578, average 0.07115316.
- Browser (:8000 serving `frontend/dist`): table with "1–5 of 5" and rows-per-page; Refresh line "0 new, 0 updated, 5 finished runs skipped (1 Vertex AI calls)"; details dialog of the FAILED run opens; Cost Analysis shows "Estimated cost per pipeline" ($0.3558 total, $0.0712 average) under the unchanged per-run view, with the billing-export note.

**Follow-up on 13 Nov: same-second fix (`78cce68`) and the 30 runs.**
- *Why the fix.* The 12 Nov filter was strictly greater (`create_time>"<newest>"`). Two runs created in the same moment as
  the newest stored one would leave the second one out until a newer run arrived. Our batches submit 4 runs at once, so
  this was a real risk. Now `new_job_ids` asks with `>=`: the newest stored run always comes back, and the existing
  check `run_store.get_details(...) is None` skips it. Cost: no extra call. Test SY9 (6.1); SY2 now expects `>=`.
- *Real check.* Vertex accepted the `>=` filter. Each batch's first Refresh: `new_runs` = the batch size, the newest run
  from before skipped, 9 calls for 4 runs (1 list + 4 run gets + 4 first-step custom jobs, the only step started).
- *The 30 runs.* 8 batches (6.4 item 50); all 35 runs stored with an estimate (`runs_without_estimate` 0 everywhere).
  Last Refresh: `{"new_runs":0,"updated_runs":0,"skipped_finished":35,"vertex_calls":1}`.
- *Running runs update.* A run stored while RUNNING has the "cost so far" (confidence Medium). The next Refresh re-fetches
  it; once finished, the stored cost becomes final (churn's batch-8 run: $0.0349 Medium → $0.0376 High).

**What each new test pins down.** See [6.1](#61-test-inventory), `test_run_store.py` (RS1–RS7) and `test_run_sync.py` (SY1–SY10).
In short: save and read back unchanged, replace instead of duplicate, data survives closing, page 1 of
25 runs = runs 15…6, filters (any-case search, status, a one-day window), unfinished IDs, cost per
pipeline from chosen inputs; first Refresh asks with no filter, a finished run is never fetched again and
an unfinished one is updated, pages and pickers make zero Vertex calls, page size 0 / 101 → 422,
a Vertex error → 502, mock mode uses the sample runs and never writes the file, the stored estimate equals
`estimate_run_cost`, the mock per-pipeline total equals the sum of the per-run costs.

**Tests & checks.** RS1–RS7, SY1–SY10 ([6.1](#61-test-inventory)); fresh pytest (237 passed, 13 Nov), lint and
build, real-mode curl in [6.2](#62-real-outputs); row 9 in [6.3](#63-checks-per-part); Rohit's runs in 6.4 item 50.

**Problems we hit & fixes.**
- Planning the batches showed two clashes (D2): one shared compiled JSON and Vertex's per-second default Job ID. Fixed in 9a before any run.
- `conftest.py` is no longer empty: an autouse fixture points `settings["runs_database"]` at a temp file, so no test touches the real `runs.db`; 6.1's setup bullet was corrected.
- The first `pkill -f "uvicorn …"` matched the shell command itself and ended it (exit 144); the server was then stopped by its PID from `ss -ltnp`.
- Runs stored in 9b had no estimate (the cost arrived in 9c). The page warns ("stored without an estimate"); deleting `runs.db` and one Refresh fixes it.
- `npm run build` wrote `frontend/dist` again (git-ignored); uvicorn serves it on :8000, which is how the browser check ran.

**Cost.** Nothing from Claude Code: tests use fakes; the Refresh checks are read calls. Rohit's 30 runs (9a) cost what 30 sample runs cost (one real run is about $0.07 by the estimate; the billing export, where there is one, is the exact answer).

**Link to other parts.** Builds on 1a/1b (table, toolbar, filters now in SQL), 1c (`job_to_dict`,
`job_details_to_dict`, details route), 2a (`estimate_run_cost`, unchanged), 2b (billing's cost per pipeline
stays for the exact cost), 0c/3a (sample pipeline and SDK logger), 7 (mock-mode test, CI).

**Demo script.** Start uvicorn in a visible terminal. Dashboard: change pages and filters → the terminal
prints nothing. Click Refresh → one `[Vertex AI call #N] PipelineJob.list filter=create_time>=…` line and the
green "0 new, 0 updated, N finished runs skipped (1 Vertex AI calls)". Cost Analysis → scroll to
"Estimated cost per pipeline". Open `docs/COST_PROOF.md` and the screenshots in `docs/price-proof/`.

**Be ready to answer.**
- *Why SQLite?* It ships with Python (no new package or server), one file, plain SQL; enough for one portal instance. A shared deployment would use Cloud SQL with the same table.
- *How do you know Refresh doesn't fetch everything?* Finished runs never change; Refresh lists only runs created after the newest stored one and re-fetches only stored runs that weren't finished. The counter shows 1 call when nothing changed.
- *What if two runs are created in the same moment?* Since `78cce68` the list asks for `create_time >=` the newest stored time, so a run with exactly that time is not missed; the newest stored run comes back too and the stored-ID check skips it (SY9). Before the fix (12 Nov) the filter was strictly greater, which could leave such a run out until a newer one arrived; batches of 4 submitted together made that worth fixing.
- *Why does the Cost per pipeline table not follow the run picker?* It is a project-wide comparison ("which pipeline costs most?"), like Cost trends; the cards and per-step table above it are the selected run.
- *Is the SQL safe?* Every value is a `?` or `:name` parameter; only the fixed words `ASC` / `DESC` and our own column names are put into the text.
- *What about deleted runs?* They stay in `runs.db` (limitation row); delete the file and Refresh to rebuild.
- *Why is the per-pipeline cost an estimate?* The company project has no billing export; when one exists, the billing table "Cost per pipeline" (2b) shows the exact cost next to it.
- *Where are the prices from?* `config.yaml` `pricing:` (copied from the Vertex AI pricing page, Mumbai, 29 Oct); `docs/COST_PROOF.md` maps each key to the code and to Google's pricing page; checked again on 13 Nov: e2-highmem-2 $0.124855638/h (portal 0.12484), pd-ssd $0.00032137 per GB-hour (portal 0.000321), run fee $0.03, all the same apart from rounding; the hand-worked run gives $0.0735, same as the portal.
- *Why does Template Name say `sample-training-pipeline` for every pipeline?* It is one template submitted under seven names (9a); the honest answer.

---

## 5. How the parts relate

| Part | Depends on | Reused by |
|---|---|---|
| 0a Project setup | – | everything (`config.yaml` template, `.gitignore`, `setup.sh`, rules) |
| 0b Skeleton | 0a (`config.yaml`) | every module: `config.py`, `main.py` routers, `api.js`, `App.jsx` sections |
| 0c Sample pipeline | 0a (bucket, service account) | 1a–1c (real runs to show), 2a (machine type `e2-highmem-2`, real runtimes in tests), 3a (the SDK's first user), 4a (`model.pkl`, 999 bytes, scikit-learn 1.5.2: the real file registered as `iris-classifier` v1 and v2) |
| 0d setup.sh fixes | 0a | security story; safe pushing |
| 0e Workflow | – | 2a, 2b (tests, commit rules) |
| 0g GitLab remote | 0a (the repo) | Part 7 (`.gitlab-ci.yml`, README replaces the starter) |
| 1a Pipeline list | 0b | 1b (filter/sort), 1c (`job_id` click), 2a/2b (run picker, `run_id`), 4a (`last_part` turned a model's resource name into the Model Name, until `59872e7` gave `model_to_dict` its own split) |
| 1b Toolbar | 1a | `format.js` reused by 1c, 2b, 3b; display-only file rule reused by Module 2 and 3b files; filter-in-the-browser pattern and "Showing X of Y" reused by 3b |
| 1c Details | 1a, 1b (`format.js`) | 2a (steps, machine types, runtimes, status via `get_pipeline_details`), 2b (`run_id`, `create_time`), 3b (`get_pipeline_details` for custom job IDs and `create_time`, `logging_url`, `short_status`, the run-level / `ml_job` log filters), Part 5 (`StatusChip.jsx` for the deployment status), 1d (`job_details_to_dict` gets `depends_on`; the graph sits in the details dialog) |
| 1d Execution graph | 0c (the real 3-step runs and their compiled DAG), 1c (`job_details_to_dict`, mock `pipeline_details`, `PipelineDetails.jsx`, `StatusChip.jsx`), 7 (test and check workflow) | Demo: the graph shows why save-model never ran; nothing else uses it yet |
| 1e Module 1 mapping tests | 1a–1c (`job_to_dict`, `task_to_dict`, `logging_url`, `machine_type_of`, `oldest_first`), 0e (test and commit workflow), 1d (`test_pipeline_graph.py` style) | Closes the first 6.5 test gap; nothing else uses it |
| 2a Estimated cost | 1c | 2b (estimate kept on billing errors, per-step shares for allocation, difference / % error), Part 5 (`compute_cost_per_hour` and `accelerator_cost_per_hour` reused on the prediction price table; "pricing passed in" pattern) |
| 2b Exact cost | 1a, 1c, 2a | 3b (run picker, now the shared `RunPicker.jsx`; `loadCost` pattern; "Run level" wording), Part 5 (`formatCost`, moved to `format.js` in `1e83d07`) |
| 3a Logging SDK | 0c (sample pipeline, `mlops-pipeline-sa` with `logging.logWriter`), 1a (Run ID meaning: the SDK's `pipeline_run_id` from `dsl.PIPELINE_JOB_ID_PLACEHOLDER` is the same billing ID 1a shows), 1c (per-step log links filter on the `ml_job` custom job, where SDK lines land; 1c's details dialog was checked on a running run during 3a's real run) | 3b log viewer: field names shown in the payload dialog (`pipeline.*`, `component.*`, `execution.*`, `stack_trace`, ...), level from the entry's `severity`, not Vertex's `jsonPayload.levelname`. (3b selects a run's logs by resource labels, not by `jsonPayload.pipeline.pipeline_job_id`, so older runs without SDK lines work too) |
| 3b Logging Viewer | 1b (browser filters, display-only toolbar), 1c (`get_pipeline_details`, `logging_url`, `short_status`, log filters), 2b (run picker pattern, "Run level" wording), 3a (SDK fields, `severity` vs `levelname`) | Later modules can reuse the shared `RunPicker.jsx`; the SDK + viewer pair is the Module 3 demo; 4a reused its route patterns (clients inside functions, temporary uvicorn :8001 for the real check) |
| 4a Model Registration (Method 1) | 0a (bucket, ADC), 0c (the sample `model.pkl`), 1a (`pipelines.last_part`, until `59872e7`), 1a/1b (Refresh, columns array, `formatTime`, `formatLabels`), 3b (route patterns) | Part 4b (Method 2 reuses the metadata rules, GCS layout, `metadata.json` and the step list); Part 5 deploys the registered models (each has a prebuilt serving container) |
| 4b Model Registration (Method 2) | 0a (bucket, `mlops-repo`, ADC, `setup.sh`), 4a (metadata rules, labels, `version_description`, `register_in_vertex`, `write_metadata`, the pickle scan for `.pkl` artifacts, steps and status screen, `metadata_form`), 3b / 4a (route patterns, temporary uvicorn :8001) | Part 5 deploys `lgbm-iris` (a custom container model; deploy is where an own image is really tested); Method 1 now also uses the version-folder guard |
| 5 Model Deployment | 2a (`compute_cost_per_hour`, `accelerator_cost_per_hour`), 2b (`formatCost`), 1a/1b/1c (`StatusChip`, columns array, Refresh, `formatTime`, `formatDuration`), 4a/4b (the registered models and versions: `iris-classifier` with its prebuilt container, `lgbm-iris` with the Cloud Build image; `mlops-pipeline-sa`; route patterns: mock check first, Google calls in their own file like `custom_image.py`, temporary uvicorn :8001), 0a (`setup.sh` service account, ADC) | Part 6 Endpoint Management: the shared `GET /api/deployments` list, `endpoint_to_rows`, `endpoint_costs`, `endpoint_client`, the operation poll route and start-then-poll; piece 7's lesson became `traffic_split_after_undeploy` (D3) and the 409 for an endpoint that still has models (D4) |
| 6 Endpoint Management | 5 (list route, rows, costs, `vertex_deploy.py`, operation route, start-then-poll, the deploy split's loop, `DeploymentTable` helpers now in `format.js`), 1c (details dialog that loads its own item), 1a/1b (Refresh, columns array), 2b (`formatCost`), `StatusChip` | The demo's clean-up (cheat sheet How to run 14) now runs in the portal; Part 7: README usage guide and DEPLOYMENT.md section 9 describe it |
| 7 Final deliverables | All modules (mock routes for `test_mock_mode.py` and the docs), 0a (`setup.sh`, `config.example.yaml` → DEPLOYMENT.md), 0b (`main.py`, Vite proxy), 0e (the checks CI repeats), 0g (GitLab remote, shared runners) | The demo: the container is a second way to run it; the docs are what evaluators read |
| 8a Audit fixes | 7 (Dockerfile, `.dockerignore`, CI checks), 1c (`get_pipeline_details`), 2a (`compare_costs`), 2b (`billing.py` query), 4a / 4b (upload routes, `model_files.py`), 6 (`load_prediction_counts`), 0b (`App.jsx`, `/api/health`), the 6 Nov audit | The demo: the MOCK DATA chip tells the panel which mode is on, and Method 2 can now build inside the container; nothing else depends on it |
| 9 Rakesh's PoC feedback | 0c / 3a (sample pipeline and its logger, now with `--name`), 1a / 1b (table, toolbar, Refresh; filters moved to SQL), 1c (`job_to_dict`, `job_details_to_dict`, details route), 2a (`estimate_run_cost`, unchanged), 2b (billing's exact cost per pipeline kept), 7 (`test_mock_mode.py`, CI) | The demo: zero-call paging, the Refresh counter, cost per pipeline, `docs/COST_PROOF.md`; Cost Analysis and Log Viewer pickers read the database |

---

## 6. Testing & verification

Everything in this section is either **run on 30 Oct 2026** (marked "re-run 30 Oct"), run on
**31 Oct 2026** for Part 3a (marked "31 Oct"), run on **1 Nov 2026** for Parts 3b and 4a (marked "1 Nov"), run on **2–3 Nov 2026** for Part 4b
(marked "2 Nov" / "3 Nov"), run on **3 Nov 2026** for Parts 5 and 6 (marked "3 Nov"), run on **4 Nov 2026** for Parts 7 and 1d (marked "4 Nov"), run on **12 Nov 2026** for Part 9 (marked "12 Nov"), or taken from Rohit's own notes (marked "(from build plan)" or "(from qa-prep.md)"). Earlier
terminal outputs were not saved, so none are invented here.

### 6.1 Test inventory
237 tests (236 test functions: P11 (pipelines) runs twice): 221 in `backend/tests/` and 16 in `sdk/test_mlops_logger.py`. IDs: **C** =
`test_costs.py`, **B** = `test_billing.py`, **A** = `test_costs_api.py`, **S** =
`test_mlops_logger.py`, **L** = `test_logs.py`, **A1–A7 (logs)** = `test_logs_api.py` (always
named with the file, so they don't mix with the cost API's A1–A14), **MF** = `test_model_files.py`,
**MM** = `test_model_metadata.py`, **MA** = `test_models_api.py`, **CF** = `test_custom_model_files.py`,
**CI** = `test_custom_image.py`, **CB** = `test_custom_image_build.py`, **CA** =
`test_custom_models_api.py`, **P** and **T** = `test_deployment_rules.py` (cost and traffic split),
**V** = `test_deployment_checks.py`, **R** = `test_deployment_rows.py`, **A1–A10 (deploy)** =
`test_deployments_api.py` (always named with "(deploy)", like the logs API's A1–A7), **U** =
`test_deployment_rules.py` (split after undeploy, Part 6), **P1 (predictions)** =
`test_deployment_rows.py` (always named with "(predictions)", so it doesn't mix with the cost
test P1), **E** = `test_endpoints_api.py`, **M** = `test_mock_mode.py`, **G** = `test_pipeline_graph.py`, **P1–P10 (pipelines)** = `test_pipelines.py` (always named with "(pipelines)", so they don't mix with the cost tests P1–P6), **RS** = `test_run_store.py`, **SY** = `test_run_sync.py` (Part 9). Expected values were worked
out by hand and agreed before each test was written (file docstrings: "agreed on 29 Oct";
3b: "agreed in the 3b chat on 1 Nov"; 4a: "agreed in the 4a chat on 1 Nov"; 4b: "agreed in the 4b chat
on 2 Nov"; Parts 5 and 6: "agreed on 3 Nov"; 1d: values given in the 1d piece 1 prompt, 4 Nov; 1e: values given in the 1e prompt, 4 Nov; Part 9: RS7, SY7 and SY8 check consistency only, with chosen inputs or against the unchanged 2a function; SY10 uses the values in `docs/COST_PROOF.md` section 4, worked out by Rohit on 13 Nov).

**How the tests are set up**
- `backend/conftest.py`: pytest finds it and puts `backend/` on the import path, so the tests can
  write `import costs`, `import billing`, `from main import app`. It was empty until Part 9; since
  `794f17e` an autouse fixture `temporary_runs_database` sets `settings["runs_database"]` to a file in
  pytest's `tmp_path`, so every test starts with an empty database and never touches the real `runs.db`.
- `config.py` reads `config.yaml` when it is imported, so a `config.yaml` must exist for the
  tests to start (any values; the maths tests don't use them).
- `test_costs.py` passes its own `TEST_PRICING` dict (a copy of the pricing block in
  `config.example.yaml`) into the estimate functions, so editing `config.yaml` can't change
  the expected values. `test_billing.py` builds rows with `make_row()`, mostly at a round rate
  of 88 INR/USD so the sums are easy to check by hand.
- `test_costs_api.py` calls the real FastAPI app with `TestClient` (needs `httpx`). An
  autouse fixture also sets `settings["pricing"]` to `TEST_PRICING` from `test_costs.py` (8a, `d35ddf0`), so the numbers don't depend on `config.yaml`, and runs `monkeypatch.setitem(settings, "use_mock_data", True)` before every test:
  all modules share that one `settings` dict, so every route uses `mock_data.json` and no
  Google call happens; monkeypatch puts the old value back after each test.
- A few tests use monkeypatch to go further: switch mock mode off and blank `billing_table`
  (A5, A13), or replace `costs.load_billing_rows` / `costs.load_all_billing_rows` with a
  function that raises `Exception("boom")` (A9, A14).
- Money is compared with `pytest.approx(..., abs=1e-6)` (6 decimals), percentages to 3
  decimals, because floats can't hold some decimals exactly.
- SDK tests (`sdk/test_mlops_logger.py`): `sdk/` has no `__init__.py`, so pytest puts `sdk/` on
  the import path and the tests can `import mlops_logger`. An autouse fixture
  `clean_environment` removes `MLOPS_LOG_LEVEL` and `CLOUD_ML_PROJECT_ID` and replaces
  `read_metadata_server` with a fake dict (service account
  `pipeline-sa@demo-project.iam.gserviceaccount.com`, machine type
  `projects/123456789012/machineTypes/e2-highmem-2`), so no network call happens.
  `std_init()` is the standard init ("STD": component `train_model`, task `train-model` /
  `7788`, a fake job resource name in asia-south1, env project `demo-project`; `project_env`
  changes the env value). `read_lines()` parses every line printed to stdout (pytest's
  `capsys`) as JSON. The SDK tests don't need `config.yaml`.
- Log tests (3b): `test_logs.py` calls the pure functions in `logs.py` with plain dicts in Cloud
  Logging's JSON shape (copied from the real run, IDs replaced) and `TASK_NAMES = {"111":
  "load-data", "222": "train-model"}`. `test_logs_api.py` puts its tests in a `TestLogsApi`
  class whose autouse fixture switches on mock mode (same `monkeypatch.setitem` as
  `test_costs_api.py`); A7 replaces `logs.load_raw_entries` with a function that raises
  `RuntimeError("boom")`.
- Model tests (4a): no test unpickles anything. `test_model_files.py` builds tiny pickles by hand
  (`fake_pickle`) or with `pickle.dumps` (only to create input bytes) and passes them to the
  scanner. `test_model_metadata.py` calls the pure rules with `valid_form(**changes)`.
  `test_models_api.py` uses a `TestModelsApi` class whose autouse fixture switches on mock mode
  and sets `bucket` `demo-bucket` and `region` `us-central1`, and posts multipart forms with
  `TestClient` (needs `python-multipart`).
- Method 2 tests (4b): nothing is imported, run, built or uploaded. `test_custom_model_files.py`
  passes bytes to the checks; `test_custom_image.py` opens the build context with `tarfile`;
  `test_custom_image_build.py` replaces `cloudbuild_v1.CloudBuildClient` with a `FakeClient` and
  `time.sleep` with a counter (monkeypatch); `test_custom_models_api.py` uses a
  `TestCustomModelsApi` class whose autouse fixture switches on mock mode and sets `bucket`,
  `region`, `project_id` and `artifact_repo`, and posts the real sample files.
- Deployment tests (Part 5): no Google call. `test_deployment_rules.py` holds
  `TEST_PREDICTION_PRICING` (a copy of the `prediction_pricing` block) and `close` (6 decimals);
  `test_deployment_checks.py` and `test_deployment_rows.py` import them, so the agreed prices are
  written once. `test_deployment_checks.py` calls `check_deploy_form(valid_form(**changes),
  TEST_PREDICTION_PRICING, "asia-south1")`. `test_deployment_rows.py` builds endpoint dicts in
  `to_dict()`'s camelCase shape (`deployed(...)` helper, IRIS / CHURN / OLD) and uses a fixed
  `NOW` = 3 Nov 2026 06:30 UTC, so running times don't depend on the clock.
  `test_deployments_api.py` has an autouse `mock_mode` fixture (same `monkeypatch.setitem` as
  `test_costs_api.py`) and a `valid_body(**changes)` helper; its mock endpoints are the same IRIS,
  CHURN and OLD dicts, stored in `mock_data.json`. A1 doesn't check cost so far or running time,
  which depend on today's date.

**Prices used (TEST_PRICING, USD per hour):** e2-highmem-2 = 2 × 0.0301 + 16 × 0.00404 =
**0.12484**; n1-standard-4 = 4 × 0.0436 + 15 × 0.00585 = **0.26215**; T4 = **0.4715**; boot disk
100 GB × 0.000321 = **0.0321**; run fee **0.03** per run. So one e2-highmem-2 step costs
0.12484 + 0.0321 = **0.15694 per hour**.

**test_costs.py (part 2a, commit `5faf9b1`; fee assert added in `1cf1701`)**
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| C1 | `test_t1_one_hour_e2_highmem_2` | Cost of one step, one hour | e2-highmem-2, no GPU, 3600 s | compute 0.12484, accelerator 0, storage 0.0321, total 0.15694, `price_known` True | 1 h × 0.12484; 1 h × 0.0321; sum |
| C2 | `test_t2_half_hour_e2_highmem_2` | Runtime is scaled by hours | e2-highmem-2, 1800 s | compute 0.06242, storage 0.01605, total 0.07847 | 0.5 h × 0.12484 and × 0.0321 |
| C3 | `test_t3_n1_standard_4_with_one_t4` | GPU cost is added | n1-standard-4 + 1 × T4, 3600 s | compute 0.26215, accelerator 0.4715, storage 0.0321, total 0.76575 | 0.26215 + 1 × 0.4715 + 0.0321 |
| C4 | `test_t4_step_that_never_ran_costs_nothing` | NOT_TRIGGERED step | machine None, runtime None | all 0, `price_known` True | No runtime = never ran = exactly $0 (known for sure) |
| C5 | `test_t5_unknown_machine_counts_compute_as_zero` | Machine missing from the table | a2-highgpu-1g, 3600 s | compute 0, storage 0.0321, total 0.0321, `price_known` False | No price → 0 and flagged; disk still counted 1 h × 0.0321 |
| C6 | `test_failed_run_from_1c` | Whole FAILED run (runtimes from a real 1c run) | steps 722 s, 203 s, never ran; FAILED | compute 0.06207694 (incl. fee), storage 0.00824792, estimated 0.07032486, High, USD, order a, b, c | 925 s: 0.12484 × 925/3600 = 0.03207694 + 0.03 fee; 0.0321 × 925/3600 = 0.00824792; sum 0.07032486 |
| C7 | `test_succeeded_run_from_1c` | Whole SUCCEEDED run | 712 + 183 + 41 = 936 s; SUCCEEDED | compute 0.06245840, storage 0.00834600, estimated 0.07080440, High, fee 0.03 | 0.12484 × 936/3600 = 0.0324584 + 0.03; 0.0321 × 936/3600 = 0.008346 |
| C8 | `test_running_run_is_medium_confidence` | Running run = cost so far | C7 steps, RUNNING | confidence Medium | Status not in SUCCEEDED / FAILED / CANCELLED |
| C9 | `test_unknown_machine_makes_run_low_confidence` | A missing price lowers confidence | C7 steps + 3600 s on a2-highgpu-1g | confidence Low | Low is checked first: a price is missing |
| C10 | `test_compare_with_actual_cost` | Difference and % error | estimate 0.0708, actual 0.0650 | difference 0.0058, % error 8.923077 | 0.0708 − 0.0650; 0.0058 / 0.0650 × 100 |
| C11 | `test_compare_without_actual_cost` | No billing data | estimate 0.0708, actual None | all three None | Nothing to compare with |
| C12 | `test_c12_step_with_its_own_50_gb_disk` | The step's own disk is used (2c, `8c04f92`) | e2-highmem-2, no GPU, 3600 s, pd-ssd 50 GB | compute 0.12484, accelerator 0, storage 0.01605, total 0.14089, `price_known` True | 50 GB × 0.000321 = 0.01605 per hour; 0.12484 + 0.01605 |
| C13 | `test_c13_gpu_step_with_no_disk_uses_default_disk` | GPU step, no disk given → default disk (2c) | n1-standard-4 + 1 × T4, 1800 s | compute 0.131075, accelerator 0.23575, storage 0.01605, total 0.382875, `price_known` True | 0.5 h × 0.26215; 0.5 h × 0.4715; 0.5 h × 0.0321 (100 GB pd-ssd) |
| C14 | `test_c14_disk_type_with_no_price_counts_as_zero` | Disk type missing from the table (2c) | e2-highmem-2, 3600 s, pd-balanced 100 GB | storage 0, total 0.12484, `price_known` False | No pd-balanced price → 0 and flagged, like a missing machine price |
| C15 | `test_compare_with_zero_actual_cost_has_no_percentage` | Actual cost 0 (8a, `787b626`) | estimate 0.0708, actual 0 | actual 0, difference 0.0708, `percent_error` None | Difference is 0.0708 − 0; a percentage of 0 would divide by zero, so there is none |

**test_billing.py (part 2b, commit `656718a`)**
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| B1 | `test_t1_sku_categories_and_run_fee` | SKU text → category; fee detection | 6 real SKU names | fee, core, RAM → compute; "SSD backed PD" → storage; "Nvidia Tesla T4 GPU" → accelerator; "Network Inter Zone Egress" → network; `is_run_fee` True only for the fee | Keyword order: gpu/tpu/nvidia, then network/egress, then " pd"/disk/storage, else compute |
| B2 | `test_t2_summary_of_one_run` | Totals per category, USD, credits, period, usage window | 7 rows at 88: core 2.20 + 1.32, RAM 0.88 + 0.44, disk 0.44 + 0.22, fee 2.64 | compute 7.48, storage 0.66, total 8.14, USD 0.0925, credits −8.14, INR, "October 2026", start 09:00, end 12:00 | 2.20 + 0.88 + 1.32 + 0.44 + 2.64 = 7.48; 0.44 + 0.22 = 0.66; 8.14 / 88 = 0.0925; earliest start is the fee row, latest end the disk row |
| B3 | `test_t3_no_rows_means_no_summary` | No rows | `[]` | None | Lets the route say "no billing rows yet" |
| B4 | `test_t4_gpu_and_network_rows` | Accelerator and network lines | GPU ₹41.492, network ₹0.88 at 88 | accelerator 41.492, network 0.88, total 42.372, USD 0.4815 | 42.372 / 88 = 0.4815 (₹41.492 = 1 h of T4 at $0.4715 × 88) |
| B5 | `test_t5_each_row_uses_its_own_rate` | INR→USD per row, never an average | ₹88 at 88, ₹270 at 90 | total 358, USD 4.00 | 88/88 + 270/90 = 1 + 3 = 4.00; an average rate of 89 would give 358/89 = 4.0225 |
| B6 | `test_t6_allocation_by_estimated_share` | Per-step actual = share of estimate | fee 2.88, core 4.00, disk 2.00; estimates 0.02 / 0.01 / 0 | 4.00 / 2.00 / 0 (USD 0.04545455 / 0.02272727 / 0); Run level 2.88 (USD 0.03272727) | Non-fee cost 6.00 split 2 : 1 : 0; fee stays at Run level; each ÷ 88 |
| B7 | `test_t7_all_estimates_zero_puts_everything_at_run_level` | Nothing to share by | same rows, estimates 0 / 0 / 0 | steps 0; Run level 8.88 (USD 0.10090909) | 2.88 + 4.00 + 2.00 = 8.88; 8.88 / 88; no division by zero |
| B8 | `test_t8_real_trial_rows` | Real rows from a trial run | fee 2.879663, core 0.250645, RAM 0.268693, disk 0.131159 at 95.98874999870618; estimates 0.142 / 0.195 / 0.075 | total 3.530160, compute 3.399001, storage 0.131159, USD 0.03677681; steps 0.224200 / 0.307881 / 0.118416; Run level 2.879663 | 3.530160 / 95.98875 = 0.03677681; non-fee 0.650497 × 142/412, 195/412, 75/412 |
| B9 | `test_t9_daily_and_monthly_trends` | Daily / monthly totals in UTC | 5 rows at 88: ₹4.40 + ₹2.64 on 27 Oct, ₹1.76 on 28 Oct, ₹0.88 at 2026-10-31T20:00Z, ₹0.88 on 2 Nov | daily 7.04 / 1.76 / 0.88 / 0.88 (USD 0.08 / 0.02 / 0.01 / 0.01); monthly Oct 9.68, Nov 0.88 (USD 0.11, 0.01) | 4.40 + 2.64 = 7.04; Oct = 7.04 + 1.76 + 0.88; 31 Oct 20:00 UTC is 1 Nov in IST but counts in October (UTC on purpose) |
| B10 | `test_t10_cost_per_pipeline` | Cost and run count per pipeline | run-a 3.52 + 1.76, run-b 1.76 (sample-training); run-c 0.88 (other-pipeline) | other-pipeline 1 run 0.88 ($0.01); sample-training 2 runs 7.04 ($0.08) | Sums per `pipeline` label, distinct run IDs counted, sorted by name |
| B11 | `test_t11_partition_windows` | Dates of the billing table to read | created 2026-10-27T08:00:30Z; created 2026-10-31T22:00Z; today 2026-10-29 | (2026-10-26, 2026-11-01); (2026-10-30, 2026-11-05); (2026-08-01, 2026-10-30) | One run: −1 day to +5 days, end exclusive; trends: today − 89 days to today + 1 = last 90 days |
| B12 | `test_t12_billing_period_label` | Invoice month text | "202610" | "October 2026" | `strptime("%Y%m")` → `strftime("%B %Y")` |
| B13 | `test_t13_query_is_limited_to_the_portal_project` | The billing query's SQL and parameters, with a fake BigQuery client (8a, `8ef47f5`) | `query_billing_rows("my-project", "p.d.t", "2026-10-01", "2026-11-01", "1")`; one fake row at 2026-10-27 10:00 → 11:00 | SQL contains `project.id = @project_id`; parameters `project_id` my-project, `run_id` 1, `from_date`, `to_date`; client made for `my-project`; `usage_start` "2026-10-27T10:00:00Z" | The project filter must be a parameter, and every other parameter must still be sent |

**test_costs_api.py (mock mode; A1–A5 and A10 in part 2a `6782bf3`, A6–A9 in 2b `cad4326`, A11–A14 in 2b `f6e1a3d`; pricing pinned to `TEST_PRICING` in 8a `d35ddf0`)**
Mock runs: SUCCEEDED `…20261020143000` (steps 142 / 195 / 75 s), FAILED `…20261021170000`
(132 / 82 s / never ran), RUNNING `…20261022073000` (150 / 139 s). All steps on e2-highmem-2.
Mock billing rows use the real trial rate 95.98874999870618 INR/USD.
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| A1 | `test_failed_run_cost` | Full cost response for the FAILED run | `GET /api/costs/<FAILED>` | 200; compute 0.03742104, storage 0.00190817, estimated 0.03932921, High, USD; actual 0.03573421, difference 0.00359500, % error 10.0604; step 1 e2-highmem-2 / 132 s; step 3 None / None | 214 s: 0.12484 × 214/3600 = 0.00742104 + 0.03; 0.0321 × 214/3600 = 0.00190817; actual ₹3.430082 / 95.98875 = 0.03573421; 0.003595 / 0.0357342 × 100 = 10.06 (actual asserts were null before 2b) |
| A2 | `test_succeeded_run_cost` | Estimate for the SUCCEEDED run | `GET /api/costs/<SUCCEEDED>` | estimated 0.04796091, High, fee 0.03 | 0.15694 × 412/3600 = 0.01796091 + 0.03 |
| A3 | `test_running_run_is_medium_confidence` | Estimate for the RUNNING run | `GET /api/costs/<RUNNING>` | estimated 0.04259879, Medium | 0.15694 × 289/3600 = 0.01259879 + 0.03; still running |
| A4 | `test_unknown_run_is_404` | Wrong job ID | `GET /api/costs/no-such-run` | 404 | Reuses 1c's 404 from `get_pipeline_details` |
| A5 | `test_no_billing_table_means_export_not_configured` | Real mode without a billing table | mock off, `billing_table` "" | `billing_configured()` False | Mock mode always counts as configured, so the rule is checked directly (no Google call) |
| A6 | `test_succeeded_run_actual_cost` | Exact cost for the SUCCEEDED run | `GET /api/costs/<SUCCEEDED>` | total ₹3.530160, compute 3.399001, storage 0.131159, network 0, accelerator 0, INR, credits −3.530160, "October 2026", USD 0.03677681; difference 0.01118410, % error 30.4107; steps 0.224200 / 0.307881 / 0.118416 + Run level 2.879663; no error | Same rows as B8; 0.04796091 − 0.03677681; 0.0111841 / 0.0367768 × 100 |
| A7 | `test_failed_run_allocation` | Allocation when a step never ran | `GET /api/costs/<FAILED>` | storage 0.110980, compute 3.319102; steps 0.339511 / 0.210909 / 0 + Run level 2.879662 | Non-fee 3.430082 − 2.879662 = 0.550420 split 132 : 82 : 0 |
| A8 | `test_running_run_has_no_billing_rows_yet` | No billing rows yet | `GET /api/costs/<RUNNING>` | actual, difference, % error, error all None; estimated 0.04259879 | No mock rows for run 3333…; the estimate still shows |
| A9 | `test_billing_error_does_not_hide_estimate` | BigQuery failure on the run route | `load_billing_rows` raises "boom" | 200; estimated 0.03932921; actual None; "boom" in `actual_error` | `actual_cost_of_run` catches the error |
| A10 | `test_pipeline_details_now_include_status` | Details route returns the run status | `GET /api/pipelines/<FAILED>` | status FAILED | `status` added to the details in 2a |
| A11 | `test_cost_trends_daily_and_monthly` | Trends from the 16 mock rows | `GET /api/cost-trends` | 200, INR; days 2026-09-15 / 09-28 / 10-20 / 10-21 at ₹3.534327 / 3.538499 / 3.530160 / 3.430082 (USD 0.03682022 / 0.03686368 / 0.03677681 / 0.03573421); Sep ₹7.072826 ($0.07368391), Oct ₹6.960242 ($0.07251102) | One mock run per day; each ÷ 95.98875; Sep = 3.534327 + 3.538499, Oct = 3.530160 + 3.430082 |
| A12 | `test_cost_trends_per_pipeline` | Cost per pipeline | `GET /api/cost-trends` | one pipeline "demo-training", 4 runs, ₹14.033068, $0.14619493 | Sum of the 4 daily totals; 4 distinct run IDs |
| A13 | `test_cost_trends_without_billing_table` | Real mode without a billing table | mock off, `billing_table` "" | 200, `billing_export_configured` False, empty lists | No Google call when there is nothing to read |
| A14 | `test_cost_trends_billing_error_is_502` | BigQuery failure on trends | `load_all_billing_rows` raises "boom" | 502, "boom" in `detail` | No estimate to keep here, so an error status is honest |

**test_mlops_logger.py (part 3a: S1–S15 in `a7ca94f`, S16 in `747bb0a`)**
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| S1 | `test_t1_parse_job_resource_name` | Region and job ID from the job resource name | `projects/123456789012/locations/asia-south1/pipelineJobs/sample-training-pipeline-20261030120000` | region `asia-south1`, job ID `sample-training-pipeline-20261030120000` | Parts 3 and 5 of the 6-part path |
| S2 | `test_t2_parse_job_resource_name_bad_input` | Bad input doesn't crash | `None`, `""`, `"not-a-resource-name"` | region and job ID both None | Not 6 parts in the right pattern → nothing to parse; logging must keep working |
| S3 | `test_t3_component_id_for` | KFP component ID | `train_model`, `load_data` | `comp-train-model`, `comp-load-data` | KFP names components "comp-" + name with `_` → `-` (confirmed in the compiled `sample_pipeline.json`) |
| S4 | `test_t4_elapsed_seconds` | Duration maths | start 100.0, now 102.5 | 2.5 | 102.5 − 100.0, rounded to 3 decimals |
| S5 | `test_t5_full_entry` | Every PRD field in one INFO line | STD init, `log_info("Training started")` | exactly 1 line; severity INFO; gcp `demo-project` / `asia-south1` / fake service account; pipeline name, run ID, job ID, template, experiment None; component `train_model` / `comp-train-model` / `7788` / `train-model` / retry None; machine type `e2-highmem-2`; hostname = this machine; image `python:3.11-slim`; duration ≥ 0; timestamp with time zone; correlation ID = job ID; request ID None; no `stack_trace` | Each value comes from the STD arguments, the fake metadata server or the parsed job resource name (FIELD SOURCES in the docstring) |
| S6 | `test_t6_trace_id_is_new_per_init` | Trace ID per step execution | STD init twice, one line each | both 32 hex characters, different | `uuid.uuid4().hex` at each init |
| S7 | `test_t7_metadata_merge` | Custom metadata | init metadata `retailer=ACME, country=IN`; call 1 `country=US, sku=SKU-1`; call 2 none | line 1 `{retailer: ACME, country: US, sku: SKU-1}`; line 2 `{retailer: ACME, country: IN}` | Call values win for that line only; init metadata is not changed |
| S8 | `test_t8_level_filter` | Verbosity | level WARNING; one call per level | only WARNING and ERROR printed | DEBUG 10 and INFO 20 are below WARNING 30 |
| S9 | `test_t9_env_var_overrides_level` | Env var beats the argument | `MLOPS_LOG_LEVEL=debug`, level ERROR, `log_debug` | 1 line, DEBUG | Env var wins and is upper-cased |
| S10 | `test_t10_unknown_level_raises` | Typo in the level | level `VERBOSE` | ValueError | Fail at init, not silently log nothing |
| S11 | `test_t11_log_exception_has_stack_trace` | Exception capture | `1 / 0` caught, `log_exception("Division failed", step="t11")` | ERROR, message, metadata `step=t11`, `stack_trace` contains "Traceback (most recent call last)" and "ZeroDivisionError" | `traceback.format_exc()` inside the `except` |
| S12 | `test_t12_log_exception_outside_except` | No current exception | `log_exception("No error here")` | ERROR, no `stack_trace` key | `sys.exc_info()` is empty, so no trace to add |
| S13 | `test_t13_works_off_gcp` | Laptop / no metadata server | metadata reads return None, init with only `component_name` | project ID, service account, machine type all None; still 1 line | Off GCP every lookup fails quietly |
| S14 | `test_t14_log_before_init` | Logging before `initialize_logger` | fresh module (reload), `log_info("before init")` | 1 line, INFO, message kept | Empty groups instead of a crash; duration counts from first use |
| S15 | `test_t15_non_json_metadata_becomes_text` | Values JSON can't handle | `run_date=datetime(2026, 10, 30, 12, 0)` | `"2026-10-30 12:00:00"` | `json.dumps(default=str)` → `str(datetime)` |
| S16 | `test_t16_project_id_argument_wins_over_env` | Project ID argument beats the env var | env `CLOUD_ML_PROJECT_ID=123456789012` (`project_env`), STD init + `project_id="demo-project"`, `log_info("x")` | `gcp.project_id` = `demo-project` | On Vertex the env var holds the project number, so the pipeline passes the ID and it must win |

**test_logs.py (part 3b, commit `d0b35d9`)**
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| L1 | `test_run_filter_with_steps` | Filter for a run with steps | `run_log_filter("run-1", ["111", "222"])` | `(resource.type="aiplatform.googleapis.com/PipelineJob" AND resource.labels.pipeline_job_id="run-1") OR (resource.type="ml_job" AND (resource.labels.job_id="111" OR resource.labels.job_id="222"))` | Run-level group OR the step group; brackets because OR binds tighter than AND |
| L2 | `test_run_filter_without_steps` | No custom jobs yet | `run_log_filter("run-1", [])` | the run-level group only | No `ml_job` group without custom jobs (no empty `()`) |
| L3 | `test_api_filter_adds_start_time` | Start time for the API | `api_log_filter("A OR B", "2026-10-31T07:25:38.123456Z")` | `timestamp>="2026-10-31T07:25:38.123456Z" AND (A OR B)` | The word `timestamp` stops the client's 24-hour default; the run filter stays bracketed |
| L4 | `test_task_names_skip_steps_that_never_ran` | Custom job → task name | load-data `111`, train-model `222`, save-model `None` | `{"111": "load-data", "222": "train-model"}` | A step that never ran has no custom job and no logs |
| L5 | `test_sdk_entry_severity_wins_over_levelname` | SDK entry → row | `ml_job` / `222`, severity ERROR, `levelname` INFO, message "Training failed", `stack_trace` | `{insert_id "a1", timestamp, severity "ERROR", task_name "train-model", message "Training failed", payload = the jsonPayload}` | Level from top-level `severity`; task from the `job_id` label |
| L6 | `test_text_entry` | Text entry | `ml_job` / `111`, `textPayload` "Job is running." | task "load-data", message "Job is running.", payload None | Text entries have no JSON payload |
| L7 | `test_run_level_entry_with_message` | Run-level entry with a message | PipelineJob resource, `jsonPayload.message` "Using system cache key." | task "Run level", message "Using system cache key." | No `job_id` label → Run level; `message` wins over the nested payload |
| L8 | `test_no_severity_no_message_shows_json` | No severity, no message, not an event | `jsonPayload` `{"levelname": "INFO", "status": "ok"}` | severity "DEFAULT", message `{"levelname": "INFO", "status": "ok"}` | The API omits DEFAULT; nothing readable, so the JSON text |
| L9 | `test_empty_stderr_line_stays_empty` | Blank stderr line (pip noise) | severity ERROR, `jsonPayload.message` "" | severity "ERROR", message "" | An existing empty message is kept, not replaced by JSON |
| L10 | `test_task_event_message` | Vertex task event | PipelineJob resource; `payload` `{state FAILED, taskName "Train model", error {code 3, message "The replica workerpool0-0 exited with a non-zero status of 1."}}` | task "Run level", message "Train model: FAILED - The replica workerpool0-0 exited with a non-zero status of 1." | Event one level down in `payload`; display names can't be matched to steps |
| L11 | `test_run_event_with_error` | Vertex run event with error | `state` PIPELINE_STATE_FAILED, error " The DAG failed because some tasks failed." | "Pipeline run: FAILED - The DAG failed because some tasks failed." | `short_status` drops the prefix; leading space stripped |
| L12 | `test_run_event_without_error` | Vertex run event | `state` PIPELINE_STATE_RUNNING | "Pipeline run: RUNNING" | No `taskName` → "Pipeline run"; no error part |

**test_logs_api.py (mock mode; part 3b, written in `21faff2`, moved here in `0b1a97e`)**
Mock log entries (`mock_data.json` → `logs`, stored newest first): FAILED `…20261021170000` 15
entries (5 run level, 5 load-data, 5 train-model), SUCCEEDED `…20261020143000` 5, RUNNING
`…20261022073000` 3.
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| A1 (logs) | `test_failed_run_oldest_first` | Response shape and order | `GET /api/logs/<FAILED>` | 200; `job_id` matches; `max_entries` 500; 15 entries; timestamps ascending; first "Pipeline run: RUNNING"; last "Pipeline run: FAILED - The DAG failed because some tasks failed. The failed tasks are: [train-model]." | Stored newest first, reversed by the route; first and last are Vertex run events |
| A2 (logs) | `test_failed_run_counts` | Severities, tasks, text entries | same | severities INFO 8, ERROR 5, DEBUG 1, WARNING 1; tasks Run level 5, load-data 5, train-model 5; 3 with payload None | Counted from the 15 mock entries (F1–F15); 3 `textPayload` entries |
| A3 (logs) | `test_sdk_error_entry` | The SDK ERROR row | entry "Training failed" | ERROR, train-model, `payload.levelname` "INFO", `stack_trace` ends with "ValueError: Deliberate failure (fail_on_purpose=True) for the dashboard demo\n", `pipeline_run_id` "2222222222222222222" | Severity, not levelname; run ID = the mock run's billing ID |
| A4 (logs) | `test_logging_url` | Console link | same | starts `https://console.cloud.google.com/logs/query;query=`, contains `;timeRange=2026-10-21T11:30:00Z%2F` and `5555555555555555502`, ends `?project=<config project_id>` | Range starts at creation time; the train-model custom job is in the filter |
| A5 (logs) | `test_succeeded_and_running_runs` | Other mock runs | `GET` SUCCEEDED and RUNNING | 5 entries (Run level 2, load-data 1, train-model 1, save-model 1); 3 entries | Counted from the mock entries |
| A6 (logs) | `test_unknown_run_is_404` | Wrong job ID | `GET /api/logs/no-such-run` | 404, "Pipeline run not found: no-such-run" | Reuses 1c's 404 from `get_pipeline_details` |
| A7 (logs) | `test_cloud_logging_error_is_502` | Cloud Logging failure | `load_raw_entries` raises "boom" | 502, detail starts "Could not load logs from Cloud Logging:" and contains "boom" | A Google problem is a 502, like 1c and 2b |

**test_model_files.py (part 4a: MF1–MF10 in `afb450f`, the INST assert in MF8 in `b75b83f`)**
`fake_pickle(module, name)` = `b"\x80\x02c" + "module\nname\n" + b")\x81}b."`: what pickle writes
for "an object of class module.name" (protocol 2, `GLOBAL` opcode), kept tiny. Nothing is
unpickled. `SKLEARN` below = `fake_pickle("sklearn.linear_model._logistic", "LogisticRegression")`.
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| MF1 | `test_file_type_from_extension` | Extension → file type | `model.pkl`, `MODEL.JOBLIB`, `model.h5` | `pickle`, `joblib`, ValueError "Only .pkl and .joblib" | Case-insensitive; the PRD's two formats only |
| MF2 | `test_size_limits` | Size limits | 0, 100 × 1024 × 1024 + 1, 999 bytes | "empty", "larger than 100 MB", passes | 0 = nothing uploaded; one byte over `MAX_MODEL_BYTES`; 999 = the real sample |
| MF3 | `test_pickle_header` | Pickle header | `b"feature,label\n1,2\n"`, `b"x^abc"`, `SKLEARN` | "not a pickle" twice, passes | A CSV and a zlib start (compressed joblib) don't start with `0x80` + protocol 2–5 |
| MF4 | `test_names_from_global_opcode` | `GLOBAL` opcode | `SKLEARN` | `(["sklearn.linear_model._logistic.LogisticRegression"], True)` | `GLOBAL`'s argument "module name" → "module.name"; the file reaches STOP |
| MF5 | `test_names_from_stack_global_opcode` | `STACK_GLOBAL` (protocol 4) | `pickle.dumps(collections.OrderedDict(a=1))` | `(["collections.OrderedDict"], True)` | Module and name = the last two strings pushed |
| MF6 | `test_names_from_memoized_module_string` | Memo tracking | `pickle.dumps([date(2026, 11, 1), time(9, 30), date(2026, 11, 2)])` | `(["datetime.date", "datetime.time"], True)` | The string "datetime" is memoized and fetched again with `BINGET` for `time`; the second date reuses the memoized class, so no duplicate |
| MF7 | `test_names_stop_at_raw_joblib_bytes` | joblib-style raw bytes | `SKLEARN` without its STOP + `b"\x06\x07raw"` | `([…LogisticRegression], False)` | `\x06` is not an opcode, `genops` raises ValueError: keep what was found, `scan_complete` False |
| MF8 | `test_unsafe_imports` | Unsafe imports, INST | `["os.system"]`, `["builtins.eval"]`, `["builtins.slice", "numpy.dtype"]`; `b"\x80\x02(ios\nsystem\n."` | "unsafe code: os.system", "unsafe code: builtins.eval", passes; INST file → `(["os.system"], True)` and `validate_model_file` raises "unsafe code: os.system" | `os` is in `UNSAFE_MODULES`, `eval` in `UNSAFE_BUILTINS`; `slice` is allowed (numpy pickles use it); `INST` imports like `GLOBAL` |
| MF9 | `test_framework_check` | Framework classes inside | Scikit-Learn + `["collections.OrderedDict"]`; XGBoost + `["sklearn.svm._classes.SVC"]`; LightGBM + `[]` | "does not look like a Scikit-Learn model (no sklearn classes inside)", "XGBoost", passes | No name starts with `sklearn.` / `xgboost.`; LightGBM is not in `FRAMEWORK_MODULES` (Method 2) |
| MF10 | `test_validate_model_file` | All checks together | `model.pkl` + `SKLEARN` + Scikit-Learn; `evil.pkl` + `fake_pickle("os", "system")` | `{"file_type": "pickle", "size_bytes": 58, "modules": ["sklearn"], "scan_complete": True}`; "unsafe code: os.system" | 3 + 50 + 5 = 58 bytes; top-level module of the one class |
| MF11 | `test_read_capped_stops_one_byte_over_the_limit` | An upload is read with a cap (8a, `83f9f23`) | 1000 bytes with limit 10; a file of limit + 5 bytes with the real 100 MB limit | 11 bytes returned and the file position is 11; `check_size` raises "larger than 100 MB" | limit + 1 bytes are enough to see "too large"; the rest is never read |

**test_model_metadata.py (part 4a, commit `fdaf314`)**
`valid_form(**changes)` = Model Name `iris-classifier`, Display Name "Iris classifier",
Description "Sample LogisticRegression on iris", Scikit-Learn 1.5.2, Python 3.11, labels
`team=fraud`, tags `baseline`, owner `rohit@example.com`, version `v1`, Dev, with `changes` applied.
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| MM1 | `test_model_name` | Model Name rule | `iris-classifier`; `Iris`, `1model`, 64 × `a` | passes; each "Model Name must start" | Vertex model ID: a–z 0–9 `_` `-`, max 63; we also require a letter first |
| MM2 | `test_version` | Version rule | `v1`, `v2-1`; `1.0`, `v`, `V1` | pass; each "Version must look like" | Vertex alias rule (letter first, no dot, at least 2 characters), lowercase only |
| MM3 | `test_number_version` | Framework / Python Version | `1.5.2`, `3.11`; `1.5.x`, `3` | pass; "Framework Version must look like", "Python Version must look like" | `\d+(\.\d+){1,2}`: 2 or 3 numbers |
| MM4 | `test_parse_labels` | Labels text → dict | `"team=fraud, stage=test"`, `""`, `"  "`, `"owner="` | `{"team": "fraud", "stage": "test"}`, `{}`, `{}`, `{"owner": ""}` | Comma split, spaces stripped, blank text = no labels; empty values are allowed |
| MM5 | `test_parse_labels_errors` | Label errors | `team`, `Team=x`, `team=Fraud Unit`, `team=a, team=b` | "must be written as key=value", "Label key 'Team'", "Label value 'Fraud Unit'", "given twice" | No `=`; uppercase key; uppercase + space in value; repeated key |
| MM6 | `test_parse_tags` | Tags text → list | `"baseline, iris"`, `""`, `"iris, iris"`, `"Big Model"` | `["baseline", "iris"]`, `[]`, `["iris"]`, "Tag 'Big Model'" | Order kept, duplicates removed; tags follow the label-key rule |
| MM7 | `test_build_labels` | Vertex labels | `{"team": "fraud"}` + `["baseline"]`, Scikit-Learn, Dev; reserved `framework` label; reserved `managed-by` tag; `team` as label and tag; 62 user labels | `{"team": "fraud", "baseline": "", "framework": "scikit-learn", "environment": "dev", "managed-by": "mlops-portal"}`; "set by the portal" ×2; "both a label and a tag"; "At most 64" | Tags become empty-value labels; 62 + 3 portal labels = 65 > 64 |
| MM8 | `test_split_labels` | Vertex labels → (labels, tags) | the MM7 labels + `iris: ""` | `({"team": "fraud", "framework": …, "environment": …, "managed-by": …}, ["baseline", "iris"])` | Empty value = tag (sorted); the rest stay labels |
| MM9 | `test_serving_image` | Prebuilt container | sklearn 1.5.2 / 1.6.1 in asia-south1; XGBoost 2.1.3 in europe-west4, 0.90 in us-central1; `me-west1`; sklearn 1.1.3; LightGBM 4.5.0; Custom 1.0 | `asia-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-5:latest`, `…sklearn-cpu.1-6…`, `europe-…/xgboost-cpu.2-1…`, `us-…/xgboost-cpu.0-90…`; `us`; "No prebuilt Vertex AI container for Scikit-Learn 1.1 (supported: 0.20, 0.22, 0.23, 0.24, 1.0, 1.2, 1.3, 1.4, 1.5, 1.6)"; "Method 2" ×2 | major.minor with `.` → `-`; region prefix us / europe / asia, else us; 1.1 is not in the 1 Nov list; no prebuilt pickle container for LightGBM / Custom |
| MM10 | `test_paths_and_description` | GCS paths, description | `my-bucket`, `iris-classifier`, `v1`, pickle / joblib; owner `rohit@example.com`, Scikit-Learn 1.5.2, 3.11, Dev | `gs://my-bucket/registered-models/iris-classifier/v1/artifacts`, `…/v1/artifacts/model.pkl`, `…/v1/metadata.json`; `…/model.joblib`; "Owner: rohit@example.com \| Framework: Scikit-Learn 1.5.2 \| Python 3.11 \| Environment: Dev" | Prebuilt containers look for exactly `model.pkl` / `model.joblib`; metadata outside the serving folder |
| MM11 | `test_check_form` | Form check order | `valid_form()`; blank Display Name, Framework `Keras`, Python `three`, empty Owner, Environment `Staging`, Model Name `Iris` | passes; "Display Name is required", "Framework must be one of: Scikit-Learn, XGBoost, LightGBM, CatBoost, PyTorch, TensorFlow, Custom", "Python Version must look like", "Owner is required", "Environment must be Dev, QA or Prod", "Model Name must start" | One wrong field at a time, each with its own message |
| MM12 | `test_build_metadata` | Metadata record | `valid_form(display_name=" Iris classifier ")` + `{artifact_location, vertex_version_id: "1"}` | the 9 form fields (display name stripped), `labels {"team": "fraud"}`, `tags ["baseline"]`, then the two registration keys | The 12 PRD fields (labels and tags parsed) plus where and when it was registered |

**test_models_api.py (mock mode; part 4a, commit `4442488`)**
A `TestModelsApi` class whose autouse fixture sets `use_mock_data` True, `bucket` `demo-bucket`,
`region` `us-central1` (monkeypatch). `FORM` = the MM form with version `v2`; `post_model(bytes,
filename="my_model.pkl", **changes)` posts it as multipart. Mock models (`mock_data.json` →
`models`): `iris-classifier` (v1) and `churn-xgb` (v2), and since `b69cff8` `lgbm-iris` (v1).
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| MA1 | `test_list_models` | Model list | `GET /api/models` | 200; names `["iris-classifier", "churn-xgb", "lgbm-iris"]` (third name since `b69cff8`); first tags `["baseline"]`, labels `{"team": "fraud"}`; second aliases `["v2"]` | The two mock models, newest first |
| MA2 | `test_register_new_version` | Mock registration | `post_model(SKLEARN)` (v2) | 200, REGISTERED; step names = `STEP_NAMES`; statuses DONE, DONE, 3 × "SKIPPED (mock mode)"; artifact location `gs://demo-bucket/registered-models/iris-classifier/v2/artifacts`; image `us-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-5:latest`; file check `{pickle, 58, ["sklearn"], True}`; original file `my_model.pkl`; `registration_method` "Method 1 (model file)" (since `59872e7`); Vertex model `projects/demo-project/locations/us-central1/models/iris-classifier`; labels, tags, owner from the form; `registered_at` ends with "Z" | Mock mode checks everything and writes nothing; region us-central1 → `us` registry |
| MA3 | `test_existing_version_is_409` | Existing version | `version="v1"` | 409, "version v1 of iris-classifier already exists" | The mock `iris-classifier` has alias v1 |
| MA4 | `test_csv_file_is_400` | Not a pickle | `b"feature,label\n1,2\n"` | 400, detail starts "Validate files: This is not a pickle" | Header check, step named |
| MA5 | `test_lightgbm_needs_method_2` | Framework without a container | LightGBM 4.5.0 | 400, "Method 2" | `serving_image` |
| MA6 | `test_bad_label_is_400` | Bad label | `labels="Team=x"` | 400, "Label key 'Team'" | `parse_labels` |
| MA7 | `test_unsafe_file_is_400` | Unsafe pickle | `fake_pickle("os", "system")` as `evil.pkl` | 400, "unsafe code: os.system" | `check_unsafe` |
| MA8 | `test_missing_file_is_422` | No file | `POST` with the form only | 422 | FastAPI's own validation: `file` is required |

**test_custom_model_files.py (part 4b, commit `b417330`)**
`GOOD_PREDICTOR` = a 13-line `predictor.py` that imports `os`, `lightgbm`, `numpy` and defines
`load(artifacts_dir)` and `predict(model, instances)`. `IMAGE` =
`asia-south1-docker.pkg.dev/my-project/mlops-repo/lgbm-iris` (no tag). `fake_pickle` as in
`test_model_files.py`. Nothing is imported, run or unpickled.
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| CF1 | `test_good_predictor` | A valid predictor | `GOOD_PREDICTOR` | `{"size_bytes": len(GOOD_PREDICTOR), "functions": ["load", "predict"], "imports": ["lightgbm", "numpy", "os"]}` | Both functions top-level with enough arguments; imports sorted |
| CF2 | `test_predictor_syntax_error` | Not valid Python | `b"def load(:\n"` | "predictor.py has a syntax error on line 1" | `ast.parse` raises `SyntaxError` with the line number |
| CF3 | `test_predictor_needs_load_and_predict` | The contract | only `predict`; `predict(instances)`; `async def predict`; both inside a class | "must define load(artifacts_dir)"; "must define predict(model, instances)" ×2; "must define load" | Missing `load`; one argument is too few; `async def` and class methods don't count (`top_level_function`) |
| CF4 | `test_predictor_bad_bytes` | Bad bytes | `b""`; `b"\xff\xfe"`; `b"x = 1\x00"`; 1 MB + 1 byte | "predictor.py is empty"; "must be UTF-8 text"; "predictor.py could not be read as Python"; "larger than 1 MB" | A null byte gives a `SyntaxError` with no line number on 3.11.4+; `MAX_PREDICTOR_BYTES` = 1 MB |
| CF5 | `test_parse_requirements` | Pins → list | comment line, `lightgbm==4.6.0  # model`, blank, `NumPy==1.26.4`, `pandas[performance]==2.2.3`, `Light_GBM==1.0` | `[("lightgbm", "4.6.0"), ("numpy", "1.26.4"), ("pandas", "2.2.3"), ("light-gbm", "1.0")]`; first two as text `["lightgbm==4.6.0", "numpy==1.26.4"]` | Comments and blanks skipped, extras allowed, PEP 503 names (lowercase, `_` → `-`); `light-gbm` ≠ `lightgbm` |
| CF6 | `test_bad_requirements` | Refused lines | `lightgbm`, `lightgbm>=4.0`; `-r x.txt`, `--index-url https://x`; `git+https://…`, `pkg @ https://…whl`; `numpy==1` twice; comments only | "line 1: write it as package==version" ×2; "options like -r, -e and --index-url are not allowed" ×2; "URLs and file paths are not allowed" ×2; "lists numpy twice"; "lists no packages" | Exact pins only, packages only from PyPI (D3) |
| CF7 | `test_framework_pin` | Framework pinned at the Framework Version | LightGBM 4.6.0 + `lightgbm 4.6.0`; + only numpy; LightGBM 4.5.0 + 4.6.0; PyTorch 2.4.1 + nothing; Custom 1.0 + nothing | passes; "must pin lightgbm==4.6.0"; "pins lightgbm==4.6.0 but Framework Version is 4.5.0"; "must pin torch==2.4.1"; passes | `FRAMEWORK_PACKAGES` (PyTorch → `torch`); Custom has no package to check |
| CF8 | `test_image_uri` | Container image URI | `IMAGE:v1`; `IMAGE@sha256:` + 64 × `a`; `gcr.io/p/i:1`, `docker.io/library/python:3.11`; `IMAGE`; `…/My-Project/…:v1` | returned unchanged ×2; "must be an Artifact Registry image" ×2; "needs a tag"; "must be an Artifact Registry image" | `<region>-docker.pkg.dev/<project>/<repo>/<image>` with `:tag` or `@sha256:`; project IDs are lowercase |
| CF9 | `test_other_artifact` | A non-pickle artifact | `model.txt` + 10 bytes; `../x`; `model.txt` + empty | `{"file_type": "other", "size_bytes": 10}`; "Artifact file name"; "The file is empty" | Name pattern has no `/` or leading `.` (can't leave the folder); 4a's size check |
| CF10 | `test_pickle_artifact` | A pickle artifact | `m.pkl` + `fake_pickle("os", "system")`; `m.pkl` + a sklearn pickle | "unsafe code: os.system"; `modules` `["sklearn"]` | `.pkl` / `.joblib` artifacts get 4a's scan with framework "Custom" |

**test_custom_image.py (part 4b, commit `9a1cc44`)**
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| CI1 | `test_build_python_version` | Base image version | `3.11.4`, `3.12`; `3.8`, `2.7` | `3.11`, `3.12`; "must be one of 3.9, 3.10, 3.11, 3.12" ×2 | major.minor, only versions with a base image (`BUILD_PYTHON_VERSIONS`) |
| CI2 | `test_dockerfile_text` | The Dockerfile | `3.11` | first line `FROM mirror.gcr.io/library/python:3.11-slim`; has `RUN pip install --no-cache-dir -r requirements.txt google-cloud-storage==2.18.2`, `USER app`, `ENV AIP_HTTP_PORT=8080`; last line `CMD ["python", "server.py"]` | Mirror base image, pinned storage library for `server.py`, non-root user, Vertex's port |
| CI3 | `test_build_context` | The `.tar.gz` | predictor text, `numpy==1.26.4\n`, `3.11` | files `Dockerfile`, `predictor.py`, `requirements.txt`, `server.py`; requirements text unchanged; `server.py` = `SERVER_FILE`; Dockerfile starts with the 3.11 `FROM` | Exactly what Cloud Build needs, with the real `serving/server.py` |
| CI4 | `test_image_uri` | Image name | `asia-south1`, `demo-project`, `mlops-repo`, `lgbm-iris`, `v1` | `asia-south1-docker.pkg.dev/demo-project/mlops-repo/lgbm-iris:v1` | Artifact Registry format; tag = the version |
| CI5 | `test_custom_paths` | GCS paths | `demo-bucket`, `lgbm-iris`, `v1`, `model.txt` | `artifact_uri` `gs://demo-bucket/registered-models/lgbm-iris/v1/artifacts`, `artifact_blob` `…/v1/artifacts/model.txt`, `source_uri` `gs://…/v1/source`, `predictor_blob`, `requirements_blob`, `context_blob` `…/v1/source/build-context.tar.gz`, `metadata_blob` `…/v1/metadata.json` | D5 layout; source kept out of the serving folder |

**test_custom_image_build.py (part 4b, commit `7807fd4`)**
`FakeClient` stands in for `CloudBuildClient`: it records the `create_build` request, returns an
object whose `.metadata.build` has id `b-1` and log URL `https://log`, and hands out fake builds
(`SimpleNamespace` with the real `cloudbuild_v1.Build.Status` values) from a list. `time.sleep` in
`custom_image` is replaced by a no-op that counts calls. Every test calls
`build_image("demo-project", "asia-south1", "demo-bucket", "registered-models/lgbm-iris/v1/source/build-context.tar.gz", "asia-south1-docker.pkg.dev/demo-project/mlops-repo/lgbm-iris:v1", "sa@demo-project.iam.gserviceaccount.com")`.
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| CB1 | `test_build_waits_until_success` | Polling until done | statuses QUEUED, WORKING, SUCCESS | returns `{"id": "b-1", "log_url": "https://log"}`; `get_build` 3 times; `sleep` 2 times; name `projects/demo-project/locations/asia-south1/builds/b-1` | Two "still running" reads, each followed by a sleep, then a final status; the regional build name (D8) |
| CB2 | `test_failed_build_raises` | A failed build | WORKING, FAILURE with `status_detail` "step 0 failed" | `RuntimeError` "Build FAILURE: step 0 failed (build log: https://log)" | Not SUCCESS → error with the build log link |
| CB3 | `test_create_build_request` | The request sent | SUCCESS | parent `projects/demo-project/locations/asia-south1`; `service_account` `projects/demo-project/serviceAccounts/sa@demo-project.iam.gserviceaccount.com`; `images` `[the image]`; `source.storage_source.object_` = the context path | Regional build, as the build account, pushes the image, reads the context from GCS |

**test_custom_models_api.py (mock mode; part 4b, commit `b69cff8`)**
A `TestCustomModelsApi` class whose autouse fixture sets `use_mock_data` True, `bucket`
`demo-bucket`, `region` `us-central1`, `project_id` `demo-project`, `artifact_repo` `mlops-repo`.
The real sample files are read from `examples/custom_model/`. `FORM` = `lgbm-iris`, "LightGBM
iris", "Custom predictor sample", LightGBM 4.6.0, Python 3.11, `team=fraud`, tag `custom`,
`rohit@example.com`, `v2`, QA; `post_custom(predictor, requirements, artifact, container_image,
**changes)` posts it as multipart. `OWN_IMAGE` =
`europe-west4-docker.pkg.dev/other-project/serving/lgbm:1.0`. Mock models now include `lgbm-iris`
(v1).
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| CA1 | `test_register_with_built_image` | Mock registration, built image | `post_custom()` | 200, REGISTERED; names = `custom_models.STEP_NAMES`; statuses DONE, DONE, 4 × "SKIPPED (mock mode)"; `registration_method` "Method 2 (custom predictor)"; image `us-central1-docker.pkg.dev/demo-project/mlops-repo/lgbm-iris:v2`; "Built by Cloud Build"; `build` None; artifact / source locations `gs://demo-bucket/registered-models/lgbm-iris/v2/artifacts` / `…/source`; routes `/predict`, `/health`, 8080; `model.txt`; file check `{other, 48463}`; predictor check `{736, [load, predict], [lightgbm, numpy, os]}`; requirements `["lightgbm==4.6.0", "numpy==1.26.4"]`; labels, tags, framework from the form; Vertex model `projects/demo-project/locations/us-central1/models/lgbm-iris`; `registered_at` ends with "Z" | The real sample (48,463 and 736 bytes); mock mode checks everything and writes nothing |
| CA2 | `test_register_with_own_image` | Own image | `container_image=OWN_IMAGE` | 200; step 4 "SKIPPED (own image)"; `serving_image` = `OWN_IMAGE`; "Provided by user" | Any Artifact Registry image with a tag is accepted, no build |
| CA3 | `test_existing_version_is_409` | Existing version | `version="v1"` | 409, "version v1 of lgbm-iris already exists" | The mock `lgbm-iris` has alias v1 |
| CA4 | `test_predictor_without_predict_is_400` | Contract | predictor `b"def load(d):\n    return d\n"` | 400, starts "Validate files: predictor.py must define predict(model, instances)" | `check_predictor`, step named |
| CA5 | `test_unpinned_requirement_is_400` | Unpinned line | `b"lightgbm>=4.0\nnumpy==1.26.4\n"` | 400, "requirements.txt line 1: write it as package==version" | `parse_requirement_line` |
| CA6 | `test_framework_version_mismatch_is_400` | Pin vs form | `framework_version="4.5.0"` | 400, "pins lightgbm==4.6.0 but Framework Version is 4.5.0" | `check_framework_pin` |
| CA7 | `test_non_artifact_registry_image_is_400` | Wrong registry | `container_image="gcr.io/p/i:1"` | 400, "must be an Artifact Registry image" | `check_image_uri` |
| CA8 | `test_old_python_needs_own_image` | Python 3.8 | `python_version="3.8"`; same + `OWN_IMAGE` | 400 "To build an image, Python Version must be one of"; 200 | Only a build needs a known base image |
| CA9 | `test_missing_requirements_file_is_422` | No requirements file | request without `requirements_file` | 422 | FastAPI's own validation: the file is required |
| CA10 | `test_oversized_predictor_is_400` | Predictor over 1 MB (8a, `83f9f23`) | `predictor.py` of about 1.2 MB | 400, "predictor.py is larger than 1 MB" | `read_capped` stops at 1 MB + 1 byte, `read_text` rejects it |

**Prices used (TEST_PREDICTION_PRICING, USD per hour, Part 5):** e2-standard-2 = 2 × 0.0301288 +
8 × 0.0040376 = **0.0925584**; e2-standard-4 = 4 × 0.0301288 + 16 × 0.0040376 = **0.1851168**;
n1-standard-2 = 2 × 0.042 + 7.5 × 0.006 = **0.129**; n1-standard-4 = 4 × 0.042 + 15 × 0.006 =
**0.258**; T4 = **0.448**; **730** hours per month.

**test_deployment_rules.py (Part 5, commit `3375973`)**
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| P1 | `test_p1_e2_standard_2_one_replica_half_hour` | One replica, half an hour | e2-standard-2, no GPU, 1 replica, 1800 s | hourly 0.0925584, daily 2.2214016, monthly 67.567632, accelerator 0, so far 0.0462792, `price_known` True | 0.0925584 × 24; × 730; × 1800/3600 |
| P2 | `test_p2_e2_standard_2_two_replicas` | Replicas multiply | e2-standard-2, 2 replicas, 3600 s | hourly 0.1851168, daily 4.4428032, monthly 135.135264 | 2 × 0.0925584; × 24; × 730 |
| P3 | `test_p3_n1_standard_4_with_one_t4` | A GPU is added | n1-standard-4 + 1 × T4, 1 replica, 3600 s | hourly 0.706, daily 16.944, monthly 515.38, accelerator 0.448, so far 0.706 | 0.258 + 0.448; × 24; × 730; one hour |
| P4 | `test_p4_n1_standard_4_two_t4_three_replicas` | GPUs and replicas together | n1-standard-4 + 2 × T4, 3 replicas | hourly 3.462, daily 83.088, monthly 2527.26, accelerator 2.688 | (0.258 + 2 × 0.448) × 3 = 1.154 × 3; 0.896 × 3 |
| P5 | `test_p5_unknown_machine_type_has_no_price` | Machine missing from the table | a2-highgpu-1g, 1 replica, 3600 s | `price_known` False; hourly, daily, monthly, accelerator, so far all None | No price → "Not available", never 0 |
| P6 | `test_p6_no_running_time_means_no_cost_so_far` | No running time | e2-standard-2, 1 replica, `running_seconds` None | so far None, hourly 0.0925584 | The hourly price is known; there is no time to multiply |
| T1 | `test_t1_first_model_gets_all_traffic` | First model on an empty endpoint | `{}`, 100 | `{"0": 100}` | `"0"` = the model being deployed |
| T2 | `test_t2_first_model_must_get_100_percent` | Empty endpoint, less than 100 | `{}`, 50 | ValueError "no deployed models yet" | The other 50% would have nowhere to go |
| T3 | `test_t3_half_and_half_and_input_unchanged` | Half and half | `{"1001": 100}`, 50 | `{"1001": 50, "0": 50}`; the input dict unchanged | int(100 / 100 × 50) = 50; a new dict is returned |
| T4 | `test_t4_two_old_models_share_the_rest` | Rounding and leftover | `{"1001": 70, "1002": 30}`, 25 | `{"1001": 53, "1002": 22, "0": 25}` | 75 left: int(52.5) = 52, int(22.5) = 22 → 74; the leftover 1% goes to the first old model |
| T5 | `test_t5_new_model_takes_everything` | 100% to the new model | `{"1001": 100}`, 100 | `{"0": 100}` | 0% left: the old model is left out (Vertex gives unlisted models 0%) |
| T6 | `test_t6_new_model_gets_no_traffic` | 0% to the new model | `{"1001": 100}`, 0 | `{"1001": 100, "0": 0}` | 100 left, all to the old model |
| T7 | `test_t7_leftover_percent_goes_to_first_model` | Leftover in order | `{"1001": 50, "1002": 50}`, 33 | `{"1001": 34, "1002": 33, "0": 33}` | 67 left: int(33.5) = 33 each → 66; leftover 1 to the first |

**test_deployment_checks.py (Part 5, commit `dffd5fd`)**
`valid_form(**changes)` = model `lgbm-iris`, version "1", endpoint `iris-endpoint`, region
asia-south1, e2-standard-2, Min 1 / Max 1, autoscaling off, target 60, no accelerator (count 0),
traffic 100, service account `mlops-pipeline-sa@demo-project.iam.gserviceaccount.com`, logging on;
checked against region asia-south1 and `TEST_PREDICTION_PRICING` (imported from
`test_deployment_rules.py`).
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| V1 | `test_v1_valid_forms_pass` | Valid forms | `valid_form()`; service account ""; autoscaling on, Max 3, target 60; n1-standard-4 + T4 × 1 | None ×4 | Empty = Vertex's default account; Max > Min; a GPU on N1 with an allowed count |
| V2 | `test_v2_model_and_version_needed` | No model | `model_name=""` | "Model and Version" | Checked first |
| V3 | `test_v3_endpoint_name` | Endpoint name pattern | "Iris Endpoint" | "Endpoint Name" | Uppercase and a space break `^[a-z][a-z0-9_-]{0,62}$` |
| V4 | `test_v4_region_must_match` | Other region | us-central1 | "Region: models are registered in asia-south1" | A model deploys only in its own region |
| V5 | `test_v5_machine_type_needs_a_price` | Unpriced machine | a2-highgpu-1g | "a2-highgpu-1g has no price" and "e2-standard-2, e2-standard-4, n1-standard-2, n1-standard-4" | The message lists the table's machine types |
| V6 | `test_v6_min_replicas_at_least_one` | Min 0 | Min 0, Max 0 | "at least 1" | Vertex keeps at least one replica running |
| V7 | `test_v7_autoscaling_off_max_equals_min` | Fixed replicas | off, Min 1, Max 2 | "With Autoscaling off" | Off → Max must equal Min |
| V8 | `test_v8_autoscaling_on_max_above_min` | Autoscaling range | on, Min 2, Max 2 | "With Autoscaling on" | On → Max must be greater |
| V9 | `test_v9_target_cpu_only_checked_with_autoscaling` | CPU target | on, Max 3, target 0 and 101; off with target 0 | "Target CPU" ×2; None | 1–100 %, only checked when autoscaling is on |
| V10 | `test_v10_accelerator_needs_a_price` | Unpriced GPU | NVIDIA_TESLA_V100 on n1-standard-4, count 1 | "NVIDIA_TESLA_V100 has no price" | Only T4 is in the table |
| V11 | `test_v11_accelerator_only_on_n1` | GPU on E2 | T4 on e2-standard-2, count 1 | "only be attached to N1" | E2 machines can't take GPUs |
| V12 | `test_v12_accelerator_count` | GPU count | T4 on n1-standard-4, count 3; no GPU, count 1 | "1, 2 or 4"; "must be 0" | `ALLOWED_ACCELERATOR_COUNTS`; no count without a GPU |
| V13 | `test_v13_traffic_split_range` | Traffic range | 101, −1; 0 | "Traffic Split" ×2; None | 0–100 %; 0 is allowed (the model stays deployed) |
| V14 | `test_v14_service_account_email` | Service account | `bob@gmail.com` | "Service Account" | Must end in `.iam.gserviceaccount.com` |

**test_deployment_rows.py (Part 5, commit `dffd5fd`; import changed in `8035744`)**
`NOW` = 2026-11-03 06:30 UTC. IRIS (`…/endpoints/1111`, `iris-endpoint`): one model `2001`
`iris-classifier` v1 on e2-standard-2, Min 1 / Max 1, `availableReplicaCount` 1, created 06:00:00Z,
traffic 100, logging on. CHURN (`2222`, `churn-endpoint`, traffic 80 / 20, no logging config):
`3001` `churn-xgb` v2 on n1-standard-4 + 1 × T4, Min 1 / Max 3, 2 available, created
05:30:00.123Z; `3002` `churn-xgb` v1 on e2-standard-2, Min 1 / Max 1, **no `status` key**, created
06:00:00.000000000Z (9 fractional digits on purpose). OLD (`3333`, `old-endpoint`, created
2026-10-30T10:00:00Z): no `deployedModels` key.
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| R1 | `test_r1_iris_one_deployed_model` | One deployed model → one row | IRIS | endpoint ID 1111, region asia-south1, `iris-classifier`, version "1", DEPLOYED, replicas 1, traffic 100, logging True, running 1800 s, hourly 0.0925584, daily 2.2214016, monthly 67.567632, so far 0.0462792 | 06:00 → 06:30 = 1800 s; P1's prices |
| R2 | `test_r2_churn_two_deployed_models` | Two models, GPU, missing status | CHURN | `3001`: replicas 2, T4 × 1, traffic 80, running 3599.877 s, hourly 1.412, daily 33.888, monthly 1030.76, accelerator 0.896, so far 1.4119517; `3002`: replicas 1, traffic 20, running 1800 s, hourly 0.0925584, so far 0.0462792, logging False | (0.258 + 0.448) × 2 available replicas; 05:30:00.123 → 06:30; 1.412 × 3599.877 / 3600; no status → Min 1; the 9-digit time is read; no logging config → False |
| R3 | `test_r3_endpoint_with_no_model_is_free` | Empty endpoint | OLD | one row "NO MODEL DEPLOYED", model None, replicas 0, running None, hourly / monthly / so far 0, `price_known` True, create time "2026-10-30T10:00:00Z" | Vertex bills only deployed models; the endpoint's own creation time |
| R4 | `test_r4_cost_per_endpoint` | Cost per endpoint | `endpoint_costs` of IRIS + CHURN + OLD rows | 3 entries in that order; churn: "n1-standard-4, e2-standard-2", replicas 3, hourly 1.5045584, daily 36.1094016, monthly 1098.327632, accelerator 0.896, so far 1.4582309, running 3599.877 s; iris: hourly 0.0925584, so far 0.0462792, replicas 1; old: "-", replicas 0, hourly 0 | 1.412 + 0.0925584; 1.4119517 + 0.0462792; the longest running time of the endpoint |
| R5 | `test_r5_unknown_machine_type_has_no_price` | Unknown price in a sum | IRIS on a2-highgpu-1g | row `price_known` False, hourly None; endpoint hourly and monthly None, `price_known` False | A sum stays None once a part is None |
| (no ID) | `test_seconds_since_no_time` | No time given | `seconds_since(None, NOW)` | None | Nothing to count from |

**test_deployments_api.py (mock mode; Part 5, commit `ad31cad`)**
`valid_body(**changes)` = `lgbm-iris` "1" into `new-endpoint`, the config region, e2-standard-2,
Min 1 / Max 1, autoscaling off, target 60, no accelerator, traffic 100, the config's
`pipeline_service_account`, logging on. Mock endpoints = R's IRIS, CHURN, OLD; mock model versions:
`iris-classifier` 1–2, `churn-xgb` 1–2, `lgbm-iris` 1. Prices come from `settings["prediction_pricing"]`
(the block copied from `config.example.yaml`).
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| A1 (deploy) | `test_a1_list_deployments_with_cost` | Dashboard + cost | `GET /api/deployments` | 200, USD; rows iris, churn, churn, old; old "NO MODEL DEPLOYED"; 3 endpoint costs; churn hourly 1.5045584, daily 36.1094016, monthly 1098.327632, accelerator 0.896, replicas 3; iris hourly 0.0925584 | The same endpoints as R4; cost so far not checked (depends on today's date) |
| A2 (deploy) | `test_a2_deploy_form_options` | Form options | `GET /api/deployments/options` | config region; machines e2-standard-2 / e2-standard-4 / n1-standard-2 / n1-standard-4 at 0.0925584 / 0.1851168 / 0.129 / 0.258; `["NVIDIA_TESLA_T4"]`; `[1, 2, 4]`; 3 models; `iris-classifier` versions ["1", "2"]; default service account = config; logging dataset `endpoint_logs` | One replica, no GPU, in config order |
| A3 (deploy) | `test_a3_deploy_to_new_endpoint` | New endpoint | `valid_body()` | 200, DEPLOYING, created True, `mock-new-endpoint`, `mock-operation`, `{"0": 100}`, logging True | A new endpoint takes the body's logging setting |
| A4 (deploy) | `test_a4_deploy_to_existing_endpoint_shares_traffic` | Into CHURN at 50% | `churn-endpoint`, `churn-xgb` "1", traffic 50 | created False, ID 2222, `{"3001": 40, "3002": 10, "0": 50}`, logging False | 50 left: 80 → 40, 20 → 10; the endpoint keeps its own logging setting (off) although the body says on |
| A5 (deploy) | `test_a5_new_endpoint_needs_100_percent` | New endpoint at 50% | traffic 50 | 400, "no deployed models yet" | T2 through the route |
| A6 (deploy) | `test_a6_unknown_version` | Version not registered | version "9" | 400, "lgbm-iris version 9 is not in the Model Registry" | Not in `model_versions` |
| A7 (deploy) | `test_a7_machine_without_price` | Unpriced machine | a2-highgpu-1g | 400, "has no price" | `check_deploy_form` |
| A8 (deploy) | `test_a8_operation_status` | Poll | `GET /api/deployments/operations/2222/mock-operation` | 200, `{"done": true, "error": null}` | Mock mode is done at once |
| A9 (deploy) | `test_a9_text_replica_count_is_422` | Wrong type | `min_replica_count="abc"` | 422 | Pydantic (`DeployRequest`) |
| A10 (deploy) | `test_a10_existing_empty_endpoint` | Existing endpoint with no model | `old-endpoint`, traffic 50; then 100 | 400 "no deployed models yet"; then 200, created False, ID 3333, `{"0": 100}` | An empty endpoint follows the same 100% rule as a new one, but isn't created again |

**test_deployment_rules.py, split after undeploy (Part 6, commit `8b40b0c`)**
Letters stand for deployed model IDs (strings "a", "b", …). U2–U8 also assert that the result adds
up to 100.
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| U1 | `test_u1_last_model_needs_no_split` | Last model | `{a: 100}`, `[a]`, remove a | `{}` | No models remain; Vertex needs no split |
| U2 | `test_u2_other_model_takes_everything` | Two models | `{a: 50, b: 50}`, `[a, b]`, remove a | `{b: 100}` | 50 × 100 // 50 = 100 |
| U3 | `test_u3_remaining_models_keep_their_ratio` | Ratio kept | `{a: 40, b: 10, c: 50}`, remove c | `{a: 80, b: 20}` | total 50: 40 × 100 // 50 = 80, 10 × 100 // 50 = 20 |
| U4 | `test_u4_leftover_percent_goes_to_first_model` | Leftover in order | `{a: 53, b: 22, c: 25}`, remove c | `{a: 71, b: 29}` | total 75: 5300 // 75 = 70, 2200 // 75 = 29 → 99; +1 to a. Not 70 / 30: the deploy's rounding down can't be undone exactly |
| U5 | `test_u5_equal_models_stay_equal` | Equal shares | `{a: 34, b: 33, c: 33}`, remove a | `{b: 50, c: 50}` | total 66: 3300 // 66 = 50 each |
| U6 | `test_u6_remaining_all_zero_share_equally` | All remaining at 0% | `{a: 100}`, `[a, b, c]`, remove a | `{b: 50, c: 50}` | Vertex leaves 0% models out of the split; total 0 → weight 1 each |
| U7 | `test_u7_equal_shares_leftover_to_first` | Equal shares + leftover | `{a: 100}`, `[a, b, c, d]`, remove a | `{b: 34, c: 33, d: 33}` | 100 // 3 = 33 each → 99; +1 to b |
| U8 | `test_u8_removing_zero_percent_model_keeps_split` | Remove a 0% model | `{a: 100}`, `[a, b]`, remove b | `{a: 100}` | a keeps everything |
| U9 | `test_u9_unknown_model_is_refused` | Unknown ID | `{a: 100}`, `[a]`, remove z | `ValueError` | "Deployed model z is not on this endpoint" |

**test_deployment_rows.py, predictions (Part 6, commit `8b40b0c`)**
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| P1 (predictions) | `test_p1_counts_summed_per_model` | Sum per model over several series | 3001: `[3, 5]` and `[2]`; 3002: `[]` | `{"3001": 10, "3002": 0}` | 3 + 5 + 2; an empty series counts 0 |

**test_endpoints_api.py (mock mode; Part 6, commits `3863e6a`, `3ea4e3d`)**
Mock endpoints = R's IRIS (1111), CHURN (2222, 80 / 20), OLD (3333, empty); mock
`prediction_counts` `{"2001": 14, "3001": 120, "3002": 0}`. DELETE calls pass `confirm_name` as a
query parameter.
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| E1 | `test_e1_one_model_endpoint` | Details, one model | `GET /api/endpoints/1111` | 200; one model 2001 `iris-classifier` "1", traffic 100, active 14, split after undeploy `{}`; `can_delete` False; `predictions_available` True | The last model needs no split; counts from mock |
| E2 | `test_e2_two_models_split_after_undeploy` | Two models | `GET /api/endpoints/2222` | 3001 → `{"3002": 100}`, 3002 → `{"3001": 100}`; active 120 and 0 | U2's rule both ways |
| E3 | `test_e3_empty_endpoint_can_be_deleted` | Empty endpoint | `GET /api/endpoints/3333` | `deployed_models` `[]`, `can_delete` True | No models remain |
| E4 | `test_e4_unknown_endpoint` | Unknown endpoint | `GET /api/endpoints/9999` | 404 | Not in mock data |
| E11 | `test_e11_id_must_be_digits` | Bad ID | `GET /api/endpoints/abc` | 400 | IDs go into resource names |
| (no ID) | `test_details_without_prediction_counts` | Monitoring failed | `endpoint_details(CHURN, None, …)` | both `active_predictions` None; `predictions_available` False | "Not available", never 0 |
| E5 | `test_e5_undeploy_sends_new_split` | Undeploy | `DELETE …/2222/deployed-models/3002`, `churn-endpoint` | 200, `mock-operation`, `{"3001": 100}`, `churn-xgb` "1" | U2 on the mock endpoint |
| E6 | `test_e6_undeploy_name_is_case_sensitive` | Wrong case | same, `Churn-endpoint` | 400 | Exact match only |
| E7 | `test_e7_undeploy_unknown_model` | Model not on endpoint | `…/deployed-models/9999` | 404 | `find_deployed_model` |
| E8 | `test_e8_delete_refused_while_models_deployed` | Delete with models | `DELETE /api/endpoints/1111`, `iris-endpoint` | 409, "still has 1 deployed model(s): iris-classifier v1" | Checked before Vertex |
| E9 | `test_e9_delete_empty_endpoint` | Delete empty | `DELETE /api/endpoints/3333`, `old-endpoint` | 200 `{"deleted": true, "endpoint_id": "3333", "endpoint_name": "old-endpoint"}` | Nothing changes in mock mode |
| E10 | `test_e10_delete_wrong_name` | Wrong name | `…/3333`, `wrong` | 400 | `check_confirmation` |
| E12 | `test_e12_undeploy_id_must_be_digits` | Bad model ID | `…/deployed-models/abc` | 400 | `check_id` |
| E13 | `test_e13_delete_needs_confirm_name` | No name | `DELETE /api/endpoints/3333` | 422 | FastAPI: required query parameter |
| E14 | `test_monitoring_error_gives_none_and_is_printed` | Swallowed Monitoring error (8a, `80378de`) | real mode, `prediction_series` raises "monitoring is down" | `load_prediction_counts` → None; stderr contains "monitoring is down" | The screen still says "Not available", the cause is no longer lost |

**test_mock_mode.py (mock mode, no credentials; Part 7, commit `6390423`)**
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| M1 | `test_every_read_route_works_without_credentials` | Mock mode makes no Google call | `use_mock_data` True; `google.auth.default` patched to raise `DefaultCredentialsError("no ADC in this test")`; GET `/api/health`, `/api/pipelines`, `/api/pipelines/<job_id>`, `/api/costs/<job_id>`, `/api/cost-trends`, `/api/logs/<job_id>`, `/api/models`, `/api/deployments/options`, `/api/deployments`, `/api/endpoints/<endpoint_id>` (job ID = first mock run, endpoint ID = first mock deployment row) | 200 for all 10; health `use_mock_data` True | Any real client would ask for ADC and fail loudly; also passes with an empty `CLOUDSDK_CONFIG` and no `GOOGLE_APPLICATION_CREDENTIALS` |

**test_pipeline_graph.py (execution graph data; Part 1d, commit `cdda664`)**
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| G1 | `test_g1_dependencies_from_pipeline_spec` | `task_dependencies` reads `dependentTasks` | `{pipelineSpec: {root: {dag: {tasks: {"load-data": {}, "train-model": {"dependentTasks": ["load-data"]}}}}}}` | `{"load-data": [], "train-model": ["load-data"]}` | Same shape as the real run's spec; a first task has no `dependentTasks` key, so it gets `[]` |
| G2 | `test_g2_no_pipeline_spec_gives_empty_map` | Missing spec doesn't crash | `{"name": "some-run"}` | `{}` | No DAG means no known dependencies; `job_details_to_dict` then gives every task `[]` |
| G3 | `test_g3_mock_api_tasks_have_depends_on` | Details route returns `depends_on` (mock mode) | `GET /api/pipelines/demo-training-pipeline-20261021170000` (FAILED mock run) | 200; every task has `depends_on`; save-model's is `["train-model"]` | Mock data follows the sample pipeline: load-data → train-model → save-model |

**test_pipelines.py (Module 1 run and step mapping; Part 1e, commit `6bc951f`)**
`FakeJob(data).to_dict()` returns `data`. Tests marked "settings" set `project_id` = `demo-project`
and `region` = `us-central1` with `monkeypatch.setitem`.
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| P1 (pipelines) | `test_p1_last_part` | Job ID from a resource name | `projects/123456/locations/asia-south1/pipelineJobs/run-1`; `None` | `run-1`; `None` | Text after the last `/`; nothing to split → `None` |
| P2 (pipelines) | `test_p2_short_status` | State shortening | `PIPELINE_STATE_SUCCEEDED`; `NOT_TRIGGERED`; `None` | `SUCCEEDED`; `NOT_TRIGGERED`; `None` | Only the run-state prefix is removed; task states have none |
| P3 (pipelines) | `test_p3_duration_seconds` | Whole seconds between times | 16:05:00Z → 16:12:30Z; 16:05:00.5Z → 16:05:10.5Z; `None, None` | 450; 10; `None` | 7 min 30 s = 450 s; the halves cancel; not started → no duration |
| P4 (pipelines) | `test_p4_work_out_trigger_type` | Scheduled / API / Manual | `scheduleName` + `trigger: api`; only the label; `labels: None`; `{}` | Scheduled; API; Manual; Manual | A schedule wins over the label; Vertex can send `labels: None` |
| P5 (pipelines) | `test_p5_job_to_dict_full_run` | Whole row of a full run (settings) | FAILED run `sample-training-pipeline-20261028160441`, billing label `987654321`, `trigger: api`, 16:05:00 → 16:12:30, template and service account | The whole 15-key dict: `run_id` `987654321`, status FAILED, 450 s, region `us-central1`, trigger API, `project_id` `demo-project` | `run_id` is the billing label; region and `project_id` come from settings, not the `123456` project number in the name |
| P6 (pipelines) | `test_p6_job_to_dict_run_not_started` | Run with almost no fields (settings) | `{name: .../pipelineJobs/run-2, state: PIPELINE_STATE_PENDING}` | `run_id` `run-2`, PENDING, `labels` `{}`, duration / template / service account `None`, Manual | No billing label yet → Job ID; missing fields stay `None` instead of crashing |
| P7 (pipelines) | `test_p7_task_that_never_ran` | NOT_TRIGGERED step (settings) | `{taskName: save-model, state: NOT_TRIGGERED}`, run 16:05:00 → 16:12:30; `machine_spec_of` replaced by a function that fails if called (2c) | machine type, accelerator type, boot disk type/size, custom job ID, log link, duration all `None`; accelerator count 0 | No `mainJob` → nothing to look up, so no Vertex AI call |
| P8 (pipelines) | `test_p8_task_that_ran` | Ran step and its log link (settings) | train-model FAILED 16:06:00 → 16:07:22, `mainJob` `.../customJobs/444`, run 16:05:00.5 → 16:12:30.2; `machine_spec_of` → e2-highmem-2, no GPU, pd-ssd 100 GB (2c) | custom job `444`, `e2-highmem-2`, `None` / 0, `pd-ssd`, 100, 82 s, URL `...job_id%3D%22444%22;timeRange=2026-10-28T16:05:00Z%2F2026-10-28T16:12:31Z?project=demo-project` | 1 min 22 s = 82 s; start rounded down to 16:05:00, end 16:12:30.2 + 1 s → 16:12:31; filter URL-encoded |
| P9 (pipelines) | `test_p9_oldest_first` | Step order | B 16:08, A 16:05, C `None` | A, B, C | ISO UTC strings sort as text by time; never started last |
| P10 (pipelines) | `test_p10_machine_spec_of` | Machine spec lookup (renamed in 2c) | `CustomJob.get` replaced: (a) n1-standard-4 + 1 × NVIDIA_TESLA_T4, `diskSpec` pd-ssd 100; (b) only `machineType` e2-highmem-2; (c) raises `NotFound("gone")` | (a) all five values; (b) e2-highmem-2, None, 0, None, None; (c) None, None, 0, None, None | Read from the custom job's first worker pool; a deleted job must not turn into "Pipeline run not found" |
| P11 (pipelines) | `test_p11_unknown_or_badly_written_job_id_is_404` | Both Vertex errors for a wrong ID (8a, `e6e2c45`) | real mode, `PipelineJob.get` raises `NotFound`; then `InvalidArgument` ("Invalid PipelineJob resource name"); ID `JOB_ID` | HTTP 404 both times | Vertex says `InvalidArgument` for a badly written name; it is still the user's mistake, not Google's |


**test_run_store.py (Part 9: RS1–RS6 in `794f17e`, RS7 in `16bb666`)**
`make_run(number, status, name)` builds a dashboard row whose times are 2026-11-`number` 10:00 UTC (run 1 is the oldest); `store_with_runs` saves them into `tmp_path / "test.db"`.
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| RS1 | `test_save_and_read_back` | Round trip | one run with labels | `list_runs` returns the same dict; `get_details` the stored details; unknown ID → None | Labels go in as JSON text and come back as a dict |
| RS2 | `test_saving_a_run_again_replaces_it` | No duplicates | run 1 RUNNING, then SUCCEEDED | one row, SUCCEEDED | `job_id` is the primary key and `INSERT OR REPLACE` replaces |
| RS3 | `test_data_survives_closing_the_file` | It is stored on disk | save, close, reopen | count 1 | A file database, not memory |
| RS4 | `test_pagination` | LIMIT / OFFSET and sort | 25 runs | offset 10 limit 10 → job-15 … job-06; offset 20 → 5 rows; total 25; oldest first limit 2 → job-01, job-02 | Newest first, page 1 skips the 10 newest |
| RS5 | `test_filters` | WHERE clause | 3 runs (churn FAILED, fraud SUCCEEDED, churn SUCCEEDED) | search `CHURN` → 03, 01; status SUCCEEDED → 03, 02; `ALL` → all; one-day UTC window → 02; churn + FAILED count 1 | LIKE ignores case; `ALL` means no filter; ISO times compare as text |
| RS6 | `test_unfinished_runs_and_newest_time` | Refresh's inputs | empty, then SUCCEEDED, RUNNING, PENDING, FAILED, CANCELLED | newest None on empty; unfinished = job-02, job-03; newest = run 5's time | Only SUCCEEDED / FAILED / CANCELLED are final |
| RS7 | `test_cost_per_pipeline` | GROUP BY sums (9c) | churn 0.10 + 0.20; fraud 0.50 + one run without estimate | churn: 2 runs, 0.30, 0.15; fraud: 2 runs, 1 without estimate, 0.50, 0.50; fraud first | Chosen inputs, plain arithmetic; SUM / AVG skip NULL |

**test_run_sync.py (Part 9: SY1–SY6 in `794f17e`, SY7–SY8 in `16bb666`, SY9 in `78cce68`, SY10 in `b258bf8`)**
An autouse fixture switches mock mode off. `FakeVertex` replaces `PipelineJob.list` (records the filter, returns runs created at or after its time, like Vertex with `>=`), `pipelines.fetch_pipeline_job` (records the ID), `job_to_dict` and `job_details_to_dict` (details with `tasks: []`).
| ID | Test name | What it checks | Input used | Expected value | Why that value is correct |
|---|---|---|---|---|---|
| SY1 | `test_first_refresh_stores_every_run` | Empty database | cloud: run 1 SUCCEEDED, run 2 RUNNING | list filter None; both fetched; `new_runs` 2, `updated_runs` 0; both stored | No newest time yet, so ask for all |
| SY2 | `test_finished_run_is_not_fetched_again_and_unfinished_is_updated` | Refresh rules | after SY1's state, run 2 becomes SUCCEEDED, run 3 PENDING appears | filter `create_time>="2026-11-02T10:00:00.000000Z"` (`>` until `78cce68`); fetched = job-02, job-03 (never job-01); result `{new 1, updated 1, skipped 1, vertex_calls 1}`; job-02 stored as SUCCEEDED | Finished runs never change; the faked fetch is not counted, the list call is |
| SY3 | `test_loading_pages_makes_zero_vertex_ai_calls` | The zero-call claim | 7 stored runs; `PipelineJob.list` / `get` raise if called | page 1 size 3 → job-04, 03, 02, total 7; `/api/pipelines` 7 rows; details of finished job-05 from the database; `VERTEX_CALLS` unchanged | Pages, pickers and finished details read only SQLite |
| SY4 | `test_bad_page_size_is_rejected` | Query limits | `page_size` 0 and 101 | 422 both | `Query(ge=1, le=100)` |
| SY5 | `test_vertex_error_on_refresh_is_502` | Google problem | `PipelineJob.list` raises "login expired" | 502, message contains "login expired" | Same 502 rule as before Part 9 |
| SY6 | `test_mock_mode_uses_sample_runs_and_no_file` | Mock mode | mock on, `status=FAILED` | total 1, FAILED; Refresh `vertex_calls` 0; `runs.db` not created | In-memory database from `mock_data.json` |
| SY7 | `test_refresh_saves_the_same_estimate_as_the_formula` | Cost stored with the run (9c) | one SUCCEEDED run with no steps | stored cost and confidence = `costs.estimate_run_cost([], "SUCCEEDED", pricing)` | Compared with the unchanged 2a function, not a hand value |
| SY8 | `test_mock_cost_per_pipeline_matches_the_per_run_costs` | Per pipeline = sum of per run (9c) | mock mode, 3 runs of one pipeline | 3 runs; total = sum of the three `/api/costs/<JOB_ID>` estimates; average = total / 3; currency = pricing currency | The table and the per-run view must agree |
| SY9 | `test_run_created_in_the_same_second_is_not_skipped` | Same-second run (`78cce68`) | job-01 stored; then job-01-twin with exactly job-01's creation time | fetched = job-01-twin only; `new_runs` 1; stored = job-01, job-01-twin | `>=` brings both back; the stored-ID check skips job-01. With the old `>` the twin was never listed |
| SY10 | `test_stored_cost_of_the_cost_proof_run_matches_the_hand_worked_value` | Stored cost = hand-worked COST_PROOF value (9c) | `TEST_PRICING`; one SUCCEEDED run with steps load-data 732 s, train-model 112 s, save-model 153 s (e2-highmem-2), Refresh, then `/api/cost-per-pipeline` | total 0.0734636611 (to 6 decimals); rounds to 0.0735; within 0.00002 of 0.073478 | COST_PROOF.md section 4 (Rohit, 13 Nov): portal total 0.0734636611 = $0.0735; by hand with Google's unrounded prices 0.073478, the gap is config's rounding |

### 6.2 Real outputs
**Taken:** 30 Oct 2026, 13:37–13:50 IST, at commit **`ea65c94`** (the app code is the same as
`423196c`; `ea65c94` only added these notes).
**Where:** a scratch copy of the repo made with `git archive HEAD` outside the repo, with a
fresh Python 3.11.16 venv (`uv venv --python 3.11` + `uv pip install -r backend/requirements.txt`;
fastapi 0.162.0, pytest 9.2.0, httpx 0.28.1, google-cloud-aiplatform 2.7.0,
google-cloud-bigquery 3.47.0, uvicorn 0.54.0) and a temporary `config.yaml` copied from
`config.example.yaml` with `use_mock_data: true`. The real `config.yaml` and the laptop's `.venv`
were not touched. Lint and build ran in `frontend/`; the build wrote to a scratch folder, not
`frontend/dist`. On the laptop the same checks are `.venv/bin/pytest backend -v`,
`npm --prefix frontend run lint` and `npm run build` inside `frontend/`.

**pytest -v**
```
platform linux -- Python 3.11.16, pytest-9.2.0, pluggy-1.7.0
collected 37 items

backend/tests/test_billing.py::test_t1_sku_categories_and_run_fee PASSED [  2%]
backend/tests/test_billing.py::test_t2_summary_of_one_run PASSED         [  5%]
backend/tests/test_billing.py::test_t3_no_rows_means_no_summary PASSED   [  8%]
backend/tests/test_billing.py::test_t4_gpu_and_network_rows PASSED       [ 10%]
backend/tests/test_billing.py::test_t5_each_row_uses_its_own_rate PASSED [ 13%]
backend/tests/test_billing.py::test_t6_allocation_by_estimated_share PASSED [ 16%]
backend/tests/test_billing.py::test_t7_all_estimates_zero_puts_everything_at_run_level PASSED [ 18%]
backend/tests/test_billing.py::test_t8_real_trial_rows PASSED            [ 21%]
backend/tests/test_billing.py::test_t9_daily_and_monthly_trends PASSED   [ 24%]
backend/tests/test_billing.py::test_t10_cost_per_pipeline PASSED         [ 27%]
backend/tests/test_billing.py::test_t11_partition_windows PASSED         [ 29%]
backend/tests/test_billing.py::test_t12_billing_period_label PASSED      [ 32%]
backend/tests/test_costs.py::test_t1_one_hour_e2_highmem_2 PASSED        [ 35%]
backend/tests/test_costs.py::test_t2_half_hour_e2_highmem_2 PASSED       [ 37%]
backend/tests/test_costs.py::test_t3_n1_standard_4_with_one_t4 PASSED    [ 40%]
backend/tests/test_costs.py::test_t4_step_that_never_ran_costs_nothing PASSED [ 43%]
backend/tests/test_costs.py::test_t5_unknown_machine_counts_compute_as_zero PASSED [ 45%]
backend/tests/test_costs.py::test_failed_run_from_1c PASSED              [ 48%]
backend/tests/test_costs.py::test_succeeded_run_from_1c PASSED           [ 51%]
backend/tests/test_costs.py::test_running_run_is_medium_confidence PASSED [ 54%]
backend/tests/test_costs.py::test_unknown_machine_makes_run_low_confidence PASSED [ 56%]
backend/tests/test_costs.py::test_compare_with_actual_cost PASSED        [ 59%]
backend/tests/test_costs.py::test_compare_without_actual_cost PASSED     [ 62%]
backend/tests/test_costs_api.py::test_failed_run_cost PASSED             [ 64%]
backend/tests/test_costs_api.py::test_succeeded_run_cost PASSED          [ 67%]
backend/tests/test_costs_api.py::test_running_run_is_medium_confidence PASSED [ 70%]
backend/tests/test_costs_api.py::test_unknown_run_is_404 PASSED          [ 72%]
backend/tests/test_costs_api.py::test_no_billing_table_means_export_not_configured PASSED [ 75%]
backend/tests/test_costs_api.py::test_succeeded_run_actual_cost PASSED   [ 78%]
backend/tests/test_costs_api.py::test_failed_run_allocation PASSED       [ 81%]
backend/tests/test_costs_api.py::test_running_run_has_no_billing_rows_yet PASSED [ 83%]
backend/tests/test_costs_api.py::test_billing_error_does_not_hide_estimate PASSED [ 86%]
backend/tests/test_costs_api.py::test_pipeline_details_now_include_status PASSED [ 89%]
backend/tests/test_costs_api.py::test_cost_trends_daily_and_monthly PASSED [ 91%]
backend/tests/test_costs_api.py::test_cost_trends_per_pipeline PASSED    [ 94%]
backend/tests/test_costs_api.py::test_cost_trends_without_billing_table PASSED [ 97%]
backend/tests/test_costs_api.py::test_cost_trends_billing_error_is_502 PASSED [100%]

=============================== warnings summary ===============================
StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
======================== 37 passed, 1 warning in 11.57s ========================
```
The one warning comes from the installed Starlette version, not from our code (harmless).

**npm run lint** (in `frontend/`)
```
> oxlint
Found 0 warnings and 0 errors.
Finished in 104ms on 19 files with 104 rules using 2 threads.
```

**npm run build** (in `frontend/`, output folder redirected to scratch)
```
✓ 1139 modules transformed.
dist/index.html                  0.32 kB │ gzip:   0.23 kB
dist/assets/index-zRYAx9G3.js  848.08 kB │ gzip: 253.75 kB
(!) Some chunks are larger than 500 kB after minification.
✓ built in 1.73s
```
The chunk-size line is a warning, not a failure (Recharts makes the bundle bigger; noted for
Part 7 in the build plan). 848 kB was the size on 30 Oct; it has grown with every part since and is
**899.84 kB** at `0224cbc` (Part 5 outputs below).

**curl in mock mode** (backend started from the scratch venv: `uvicorn main:app --port 8000`
inside `backend/`; the uvicorn log showed every request below with the same status).
| Command | HTTP | Key fields in the JSON |
|---|---|---|
| `curl -s http://localhost:8000/api/health` | 200 | `{"status": "ok", "project_id": "<PROJECT_ID>", "region": "asia-south1", "use_mock_data": true}` (the temp config held the example placeholder) |
| `curl -s http://localhost:8000/api/pipelines` | 200 | 3 runs, newest first: RUNNING `…073000` 300 s Scheduled run_id 3333…; FAILED `…170000` 225 s Manual 2222…; SUCCEEDED `…143000` 430 s Manual 1111… |
| `curl -s http://localhost:8000/api/pipelines/demo-training-pipeline-20261020143000` | 200 | status SUCCEEDED, run_id 1111…, parameters `{fail_on_purpose: false, bucket: "demo-project-mlops"}`; tasks load-data 142 s, train-model 195 s, save-model 75 s, all SUCCEEDED on e2-highmem-2 with log links; run `logging_url` starts `https://console.cloud.google.com/logs/query;query=resource.t…` |
| `curl -s http://localhost:8000/api/pipelines/demo-training-pipeline-20261021170000` | 200 | status FAILED, `fail_on_purpose: true`; load-data SUCCEEDED 132 s, train-model FAILED 82 s, save-model NOT_TRIGGERED with runtime / machine / log link all null |
| `curl -s http://localhost:8000/api/pipelines/demo-training-pipeline-20261022073000` | 200 | status RUNNING; load-data SUCCEEDED 150 s, train-model RUNNING 139 s |
| `curl -s http://localhost:8000/api/costs/demo-training-pipeline-20261020143000` | 200 | estimated 0.04796091 (compute 0.04428724, storage 0.00367367, accelerator 0), High, USD, fee 0.03; per step 0.00619041 / 0.00850092 / 0.00326958; actual ₹3.53016 (compute 3.399001, storage 0.131159, network 0, accelerator 0), INR, USD 0.03677681, credits −3.53016, "October 2026"; **difference 0.01118410, % error 30.4107**; allocated ₹0.2242 / 0.307881 / 0.118416 + Run level 2.879663 (USD 0.00233569 / 0.00320747 / 0.00123364 / 0.03000001); `actual_error` null |
| `curl -s http://localhost:8000/api/costs/demo-training-pipeline-20261021170000` | 200 | estimated 0.03932921 (compute 0.03742104, storage 0.00190817), High; per step 0.00575447 / 0.00357474 / 0; actual ₹3.430082 = USD 0.03573421; **difference 0.00359500, % error 10.0604**; allocated ₹0.339511 / 0.210909 / 0 + Run level 2.879662 |
| `curl -s http://localhost:8000/api/costs/demo-training-pipeline-20261022073000` | 200 | estimated 0.04259879 (compute 0.04002188, storage 0.00257692), **Medium**; per step 0.00653917 / 0.00605963; actual, difference, % error all null (no billing rows yet); `billing_export_configured` true |
| `curl -s http://localhost:8000/api/cost-trends` | 200 | configured true, INR; daily 2026-09-15 ₹3.534327, 2026-09-28 ₹3.538499, 2026-10-20 ₹3.53016, 2026-10-21 ₹3.430082; monthly 2026-09 ₹7.072826 ($0.07368391), 2026-10 ₹6.960242 ($0.07251102); per pipeline demo-training 4 runs ₹14.033068 ($0.14619492) |
| `curl -s http://localhost:8000/api/pipelines/no-such-run` | 404 | `{"detail": "Pipeline run not found: no-such-run"}` |
| `curl -s http://localhost:8000/api/costs/no-such-run` | 404 | `{"detail": "Pipeline run not found: no-such-run"}` |

Every number above matches the agreed expected values in 6.1.

**Fresh outputs for Part 3a (31 Oct 2026, 13:27–13:31 IST, commit `747bb0a`)**
**Where:** the laptop's own `.venv` (Python 3.11.17, pytest 9.1.1) with the real `config.yaml`
present (the backend tests switch to mock mode, the SDK tests never read it; no Google calls).

`.venv/bin/pytest backend sdk -q`
```
.....................................................                    [100%]
...
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
53 passed, 14 warnings in 4.50s
```
The 14 warnings: 13 `FutureWarning`s from `google.api_core` ("Google will stop supporting"
Python 3.11 "once it reaches its end of life (2027-10-24)") and the same
`StarletteDeprecationWarning` as in the 30 Oct output. None come from our code.

`.venv/bin/pytest sdk -v -p no:warnings` (the 16 new tests by name)
```
sdk/test_mlops_logger.py::test_t1_parse_job_resource_name PASSED         [  6%]
sdk/test_mlops_logger.py::test_t2_parse_job_resource_name_bad_input PASSED [ 12%]
sdk/test_mlops_logger.py::test_t3_component_id_for PASSED                [ 18%]
sdk/test_mlops_logger.py::test_t4_elapsed_seconds PASSED                 [ 25%]
sdk/test_mlops_logger.py::test_t5_full_entry PASSED                      [ 31%]
sdk/test_mlops_logger.py::test_t6_trace_id_is_new_per_init PASSED        [ 37%]
sdk/test_mlops_logger.py::test_t7_metadata_merge PASSED                  [ 43%]
sdk/test_mlops_logger.py::test_t8_level_filter PASSED                    [ 50%]
sdk/test_mlops_logger.py::test_t9_env_var_overrides_level PASSED         [ 56%]
sdk/test_mlops_logger.py::test_t10_unknown_level_raises PASSED           [ 62%]
sdk/test_mlops_logger.py::test_t11_log_exception_has_stack_trace PASSED  [ 68%]
sdk/test_mlops_logger.py::test_t12_log_exception_outside_except PASSED   [ 75%]
sdk/test_mlops_logger.py::test_t13_works_off_gcp PASSED                  [ 81%]
sdk/test_mlops_logger.py::test_t14_log_before_init PASSED                [ 87%]
sdk/test_mlops_logger.py::test_t15_non_json_metadata_becomes_text PASSED [ 93%]
sdk/test_mlops_logger.py::test_t16_project_id_argument_wins_over_env PASSED [100%]
============================== 16 passed in 0.04s ==============================
```

`npm --prefix frontend run lint`
```
> frontend@0.0.0 lint
> oxlint
```
Exit code 0. The installed oxlint (1.90.0) prints nothing when there is nothing to report,
unlike the 30 Oct version's "Found 0 warnings and 0 errors." 3a changed no frontend file.

**curl:** not run on 31 Oct. uvicorn was not running on port 8000 at the time of these checks
(`curl` to `/api/health` got no answer), and 3a changed no backend file, so the 30 Oct curl
results above still describe the current backend.

**Pipeline compile + spec check** (compile only, never submitted)
`.venv/bin/python -c "import sys; sys.path.insert(0, 'pipelines'); import sample_pipeline; sample_pipeline.compile_pipeline()"`,
then a print-only Python check of `pipelines/sample_pipeline.json` (git-ignored):
```
Pipeline compiled to pipelines/sample_pipeline.json
components: ['comp-load-data', 'comp-save-model', 'comp-train-model']
exec-load-data image: python:3.11-slim embedded: True import: True
exec-save-model image: python:3.11-slim embedded: True import: True
exec-train-model image: python:3.11-slim embedded: True import: True
(per task: job_resource_name {{$.pipeline_job_resource_name}}, run_id {{$.pipeline_job_uuid}},
 task_name {{$.pipeline_task_name}}, task_id {{$.pipeline_task_uuid}}: all three tasks)
load-data log_level = {'componentInputParameter': 'log_level'}
save-model log_level = {'componentInputParameter': 'log_level'}
train-model log_level = {'componentInputParameter': 'log_level'}
root log_level: {'defaultValue': 'INFO', 'isOptional': True, 'parameterType': 'STRING'}
root project_id: {'parameterType': 'STRING'}
load-data project_id = {'componentInputParameter': 'project_id'}
save-model project_id = {'componentInputParameter': 'project_id'}
train-model project_id = {'componentInputParameter': 'project_id'}
ALL CHECKS PASSED
```
`wc -l`: `sdk/mlops_logger.py` 210, `pipelines/sample_pipeline.py` 245.

**Fresh outputs for Part 3b (1 Nov 2026, about 13:23 IST, commit `21061c7`)**
**Where:** the laptop's own `.venv` (Python 3.11.17, pytest 9.1.1, fastapi 0.162.0,
google-cloud-logging 3.17.0) with the real `config.yaml` present (the backend tests switch to
mock mode; no Google calls in pytest).

`.venv/bin/pytest backend sdk -q`
```
........................................................................ [100%]
...
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
72 passed, 14 warnings in 3.46s
```
Same 14 warnings as on 31 Oct (Google's Python 3.11 `FutureWarning`s and Starlette's httpx
notice), none from our code.

`.venv/bin/pytest backend/tests/test_logs.py backend/tests/test_logs_api.py -v -p no:warnings` (the 19 new tests by name)
```
backend/tests/test_logs.py::test_run_filter_with_steps PASSED            [  5%]
backend/tests/test_logs.py::test_run_filter_without_steps PASSED         [ 10%]
backend/tests/test_logs.py::test_api_filter_adds_start_time PASSED       [ 15%]
backend/tests/test_logs.py::test_task_names_skip_steps_that_never_ran PASSED [ 21%]
backend/tests/test_logs.py::test_sdk_entry_severity_wins_over_levelname PASSED [ 26%]
backend/tests/test_logs.py::test_text_entry PASSED                       [ 31%]
backend/tests/test_logs.py::test_run_level_entry_with_message PASSED     [ 36%]
backend/tests/test_logs.py::test_no_severity_no_message_shows_json PASSED [ 42%]
backend/tests/test_logs.py::test_empty_stderr_line_stays_empty PASSED    [ 47%]
backend/tests/test_logs.py::test_task_event_message PASSED               [ 52%]
backend/tests/test_logs.py::test_run_event_with_error PASSED             [ 57%]
backend/tests/test_logs.py::test_run_event_without_error PASSED          [ 63%]
backend/tests/test_logs_api.py::TestLogsApi::test_failed_run_oldest_first PASSED [ 68%]
backend/tests/test_logs_api.py::TestLogsApi::test_failed_run_counts PASSED [ 73%]
backend/tests/test_logs_api.py::TestLogsApi::test_sdk_error_entry PASSED [ 78%]
backend/tests/test_logs_api.py::TestLogsApi::test_logging_url PASSED     [ 84%]
backend/tests/test_logs_api.py::TestLogsApi::test_succeeded_and_running_runs PASSED [ 89%]
backend/tests/test_logs_api.py::TestLogsApi::test_unknown_run_is_404 PASSED [ 94%]
backend/tests/test_logs_api.py::TestLogsApi::test_cloud_logging_error_is_502 PASSED [100%]
============================== 19 passed in 2.79s ==============================
```

`npm --prefix frontend run lint`
```
> frontend@0.0.0 lint
> oxlint
```
Exit code 0 (oxlint prints nothing when there is nothing to report).

`npm --prefix frontend run build`
```
vite v8.3.5 building client environment for production...
✓ 1143 modules transformed.
dist/index.html                  0.32 kB │ gzip:   0.23 kB
dist/assets/index-y7kKnbDv.js  853.19 kB │ gzip: 255.20 kB
(!) Some chunks are larger than 500 kB after minification.
✓ built in 698ms
```
Exit code 0; the chunk warning is the same Recharts one as on 30 Oct (848 → 853 kB with the
Log Viewer files).

**curl** against the backend already running on port 8000 in **real mode** (`use_mock_data:
false`, company ADC; read-only routes, Cloud Logging reads are free):
| Command | HTTP | Key fields in the JSON |
|---|---|---|
| `curl -s http://localhost:8000/api/logs/sample-training-pipeline-20261031125538` (twice, `-w "%{time_total}"`) | 200, 200 | 6.20 s and 4.32 s; 169 entries, `max_entries` 500; INFO 138 / ERROR 29 / DEBUG 1 / WARNING 1; Run level 11 / load-data 63 / train-model 95; first "Pipeline run: RUNNING", last "Job failed."; 5 SDK lines; 163 distinct `insert_id`s, 169 distinct `insert_id`-`timestamp` keys; `logging_url` starts `https://console.cloud.google.com/logs/query;query=%28resource.type%3D%22aip…` |
| `curl -s http://localhost:8000/api/logs/sample-training-pipeline-20261028160441` | 200 | 119 entries; INFO 91 / ERROR 28 |
| `curl -s http://localhost:8000/api/logs/no-such-run` | 404 | `{"detail": "Pipeline run not found: no-such-run"}` |

Every number matches the 3b chat's real outputs (temporary uvicorn :8001 and `gcloud`, 1 Nov).

**Fresh outputs for Part 4a (1 Nov 2026, about 21:40 IST, commit `f8b989a`)**
**Where:** the laptop's own `.venv` (Python 3.11.17, pytest 9.1.1, fastapi 0.162.0,
python-multipart 0.0.33, google-cloud-aiplatform 2.6.0, google-cloud-storage 3.17.1) with the
real `config.yaml` present (the backend tests switch to mock mode; no Google calls in pytest).

`.venv/bin/pytest backend sdk -q`
```
........................................................................ [ 70%]
..............................                                           [100%]
...
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
102 passed, 14 warnings in 3.40s
```
Same 14 warnings as on 31 Oct (Google's Python 3.11 `FutureWarning`s and Starlette's httpx
notice), none from our code.

`.venv/bin/pytest backend/tests/test_model_files.py backend/tests/test_model_metadata.py backend/tests/test_models_api.py -v -p no:warnings` (the 30 new tests by name)
```
backend/tests/test_model_files.py::test_file_type_from_extension PASSED  [  3%]
backend/tests/test_model_files.py::test_size_limits PASSED               [  6%]
backend/tests/test_model_files.py::test_pickle_header PASSED             [ 10%]
backend/tests/test_model_files.py::test_names_from_global_opcode PASSED  [ 13%]
backend/tests/test_model_files.py::test_names_from_stack_global_opcode PASSED [ 16%]
backend/tests/test_model_files.py::test_names_from_memoized_module_string PASSED [ 20%]
backend/tests/test_model_files.py::test_names_stop_at_raw_joblib_bytes PASSED [ 23%]
backend/tests/test_model_files.py::test_unsafe_imports PASSED            [ 26%]
backend/tests/test_model_files.py::test_framework_check PASSED           [ 30%]
backend/tests/test_model_files.py::test_validate_model_file PASSED       [ 33%]
backend/tests/test_model_metadata.py::test_model_name PASSED             [ 36%]
backend/tests/test_model_metadata.py::test_version PASSED                [ 40%]
backend/tests/test_model_metadata.py::test_number_version PASSED         [ 43%]
backend/tests/test_model_metadata.py::test_parse_labels PASSED           [ 46%]
backend/tests/test_model_metadata.py::test_parse_labels_errors PASSED    [ 50%]
backend/tests/test_model_metadata.py::test_parse_tags PASSED             [ 53%]
backend/tests/test_model_metadata.py::test_build_labels PASSED           [ 56%]
backend/tests/test_model_metadata.py::test_split_labels PASSED           [ 60%]
backend/tests/test_model_metadata.py::test_serving_image PASSED          [ 63%]
backend/tests/test_model_metadata.py::test_paths_and_description PASSED  [ 66%]
backend/tests/test_model_metadata.py::test_check_form PASSED             [ 70%]
backend/tests/test_model_metadata.py::test_build_metadata PASSED         [ 73%]
backend/tests/test_models_api.py::TestModelsApi::test_list_models PASSED [ 76%]
backend/tests/test_models_api.py::TestModelsApi::test_register_new_version PASSED [ 80%]
backend/tests/test_models_api.py::TestModelsApi::test_existing_version_is_409 PASSED [ 83%]
backend/tests/test_models_api.py::TestModelsApi::test_csv_file_is_400 PASSED [ 86%]
backend/tests/test_models_api.py::TestModelsApi::test_lightgbm_needs_method_2 PASSED [ 90%]
backend/tests/test_models_api.py::TestModelsApi::test_bad_label_is_400 PASSED [ 93%]
backend/tests/test_models_api.py::TestModelsApi::test_unsafe_file_is_400 PASSED [ 96%]
backend/tests/test_models_api.py::TestModelsApi::test_missing_file_is_422 PASSED [100%]
============================== 30 passed in 3.36s ==============================
```

`npm --prefix frontend run lint`
```
> frontend@0.0.0 lint
> oxlint
```
Exit code 0 (oxlint prints nothing when there is nothing to report).

`npm --prefix frontend run build`
```
vite v8.3.5 building client environment for production...
✓ 1149 modules transformed.
dist/index.html                  0.32 kB │ gzip:   0.23 kB
dist/assets/index-6bQFsyx4.js  866.13 kB │ gzip: 258.83 kB
(!) Some chunks are larger than 500 kB after minification.
✓ built in 952ms
```
Exit code 0; the same Recharts chunk warning (853 → 866 kB with the Model Registry files).

**curl** against the backend already running on port 8000 in **real mode** (`use_mock_data:
false`, company ADC; read-only, `Model.list` is free):
| Command | HTTP | Key fields in the JSON |
|---|---|---|
| `curl -s http://localhost:8000/api/models` | 200 (0.43 s) | **one row** (the model with two versions): `model_name` `iris-classifier`, `version_id` "2", `version_aliases` `["v2", "default"]`, `framework` scikit-learn, `environment` dev, `labels` `{"team": "dataops"}`, `tags` `["baseline"]`, `artifact_uri` `gs://<BUCKET>/registered-models/iris-classifier/v2/artifacts`, `serving_image` `asia-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-5:latest`, `version_description` "Owner: <OWNER_EMAIL> \| Framework: Scikit-Learn 1.5.2 \| Python 3.11 \| Environment: Dev", `create_time` 2026-11-01T15:51:01Z, `version_create_time` 2026-11-01T16:04:26Z |

Earlier read-only checks of piece 3 (temporary uvicorn on :8001 with the real `config.yaml`,
1 Nov, before any registration): `GET /api/models` → `[]`; a `POST` with `backend/conftest.py`
sent as `model.pkl` → 400 `{"detail": "Validate files: This is not a pickle or joblib file
(compressed joblib files are not supported: save with joblib.dump(model, path) without
compress)"}`, before any cloud call.

**Fresh outputs for Part 4b (3 Nov 2026, about 01:27 IST, commit `7807fd4`)**
**Where:** the laptop's own `.venv` (Python 3.11.17, pytest 9.1.1, fastapi 0.162.0,
google-cloud-build 3.42.0, google-cloud-storage 3.17.1, google-cloud-aiplatform 2.6.0) with the real `config.yaml` present (the backend tests switch to mock mode
or use a fake Cloud Build client; no Google calls in pytest).

`.venv/bin/pytest backend sdk -q`
```
........................................................................ [ 55%]
.........................................................                [100%]
...
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
129 passed, 14 warnings in 9.15s
```
Same 14 warnings as before (Google's Python 3.11 `FutureWarning`s and Starlette's httpx notice),
none from our code.

`.venv/bin/pytest backend/tests/test_custom_model_files.py backend/tests/test_custom_image.py backend/tests/test_custom_image_build.py backend/tests/test_custom_models_api.py -v -p no:warnings` (the 27 new tests by name)
```
backend/tests/test_custom_model_files.py::test_good_predictor PASSED     [  3%]
backend/tests/test_custom_model_files.py::test_predictor_syntax_error PASSED [  7%]
backend/tests/test_custom_model_files.py::test_predictor_needs_load_and_predict PASSED [ 11%]
backend/tests/test_custom_model_files.py::test_predictor_bad_bytes PASSED [ 14%]
backend/tests/test_custom_model_files.py::test_parse_requirements PASSED [ 18%]
backend/tests/test_custom_model_files.py::test_bad_requirements PASSED   [ 22%]
backend/tests/test_custom_model_files.py::test_framework_pin PASSED      [ 25%]
backend/tests/test_custom_model_files.py::test_image_uri PASSED          [ 29%]
backend/tests/test_custom_model_files.py::test_other_artifact PASSED     [ 33%]
backend/tests/test_custom_model_files.py::test_pickle_artifact PASSED    [ 37%]
backend/tests/test_custom_image.py::test_build_python_version PASSED     [ 40%]
backend/tests/test_custom_image.py::test_dockerfile_text PASSED          [ 44%]
backend/tests/test_custom_image.py::test_build_context PASSED            [ 48%]
backend/tests/test_custom_image.py::test_image_uri PASSED                [ 51%]
backend/tests/test_custom_image.py::test_custom_paths PASSED             [ 55%]
backend/tests/test_custom_image_build.py::test_build_waits_until_success PASSED [ 59%]
backend/tests/test_custom_image_build.py::test_failed_build_raises PASSED [ 62%]
backend/tests/test_custom_image_build.py::test_create_build_request PASSED [ 66%]
backend/tests/test_custom_models_api.py::TestCustomModelsApi::test_register_with_built_image PASSED [ 70%]
backend/tests/test_custom_models_api.py::TestCustomModelsApi::test_register_with_own_image PASSED [ 74%]
backend/tests/test_custom_models_api.py::TestCustomModelsApi::test_existing_version_is_409 PASSED [ 77%]
backend/tests/test_custom_models_api.py::TestCustomModelsApi::test_predictor_without_predict_is_400 PASSED [ 81%]
backend/tests/test_custom_models_api.py::TestCustomModelsApi::test_unpinned_requirement_is_400 PASSED [ 85%]
backend/tests/test_custom_models_api.py::TestCustomModelsApi::test_framework_version_mismatch_is_400 PASSED [ 88%]
backend/tests/test_custom_models_api.py::TestCustomModelsApi::test_non_artifact_registry_image_is_400 PASSED [ 92%]
backend/tests/test_custom_models_api.py::TestCustomModelsApi::test_old_python_needs_own_image PASSED [ 96%]
backend/tests/test_custom_models_api.py::TestCustomModelsApi::test_missing_requirements_file_is_422 PASSED [100%]
============================== 27 passed in 5.89s ==============================
```

`npm --prefix frontend run lint`
```
> frontend@0.0.0 lint
> oxlint
```
Exit code 0 (oxlint prints nothing when there is nothing to report). The UI piece (`8389536`)
was also built with `vite build` into a temporary folder on 2 Nov: exit 0, with the same Recharts
chunk-size warning.

**curl** against the backend already running on port 8000 in **real mode** (`use_mock_data:
false`, company ADC; read-only, `Model.list` is free):
| Command | HTTP | Key fields in the JSON |
|---|---|---|
| `curl -s http://localhost:8000/api/models` | 200 (0.35 s) | **two rows**, newest first. `lgbm-iris`: `version_id` "2", `version_aliases` `["v2", "default"]`, `framework` lightgbm, `environment` qa, `labels` `{"team": "dataops"}`, `tags` `["custom"]`, `artifact_uri` `gs://<BUCKET>/registered-models/lgbm-iris/v2/artifacts`, `serving_image` `<REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/lgbm-iris:v1` (v2 uses the v1 image), `version_description` "Owner: <OWNER_EMAIL> \| Framework: LightGBM 4.6.0 \| Python 3.11 \| Environment: QA", `create_time` 2026-11-02T16:26:20Z, `version_create_time` 2026-11-02T19:27:36Z. `iris-classifier`: unchanged from 4a (v2 default, `sklearn-cpu.1-5:latest`) |

Earlier read-only check of piece 4 (temporary uvicorn on :8001 with the real `config.yaml`,
2 Nov): a `POST /api/models/custom` with `requirements.txt` sent as `predictor_file` → 400
`{"detail": "Validate files: predictor.py has a syntax error on line 1: invalid syntax"}`, before
any cloud call; `GET /api/models` on :8001 returned the same models as :8000.

**Fresh outputs for Part 5 (3 Nov 2026, about 14:50 IST, commit `0224cbc`)**
**Where:** the laptop's own `.venv` (Python 3.11.17) with the real `config.yaml` present (the
backend tests switch to mock mode or use fixed values; no Google calls in pytest).

`.venv/bin/pytest backend sdk -q` (last lines)
```
...
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
172 passed, 14 warnings in 3.85s
```
Same 14 warnings as before (Google's Python 3.11 `FutureWarning`s and Starlette's httpx notice),
none from our code.

`.venv/bin/pytest backend/tests/test_deployment_rules.py backend/tests/test_deployment_checks.py backend/tests/test_deployment_rows.py backend/tests/test_deployments_api.py -v -p no:warnings` (the 43 new tests by name)
```
backend/tests/test_deployment_rules.py::test_p1_e2_standard_2_one_replica_half_hour PASSED [  2%]
backend/tests/test_deployment_rules.py::test_p2_e2_standard_2_two_replicas PASSED [  4%]
backend/tests/test_deployment_rules.py::test_p3_n1_standard_4_with_one_t4 PASSED [  6%]
backend/tests/test_deployment_rules.py::test_p4_n1_standard_4_two_t4_three_replicas PASSED [  9%]
backend/tests/test_deployment_rules.py::test_p5_unknown_machine_type_has_no_price PASSED [ 11%]
backend/tests/test_deployment_rules.py::test_p6_no_running_time_means_no_cost_so_far PASSED [ 13%]
backend/tests/test_deployment_rules.py::test_t1_first_model_gets_all_traffic PASSED [ 16%]
backend/tests/test_deployment_rules.py::test_t2_first_model_must_get_100_percent PASSED [ 18%]
backend/tests/test_deployment_rules.py::test_t3_half_and_half_and_input_unchanged PASSED [ 20%]
backend/tests/test_deployment_rules.py::test_t4_two_old_models_share_the_rest PASSED [ 23%]
backend/tests/test_deployment_rules.py::test_t5_new_model_takes_everything PASSED [ 25%]
backend/tests/test_deployment_rules.py::test_t6_new_model_gets_no_traffic PASSED [ 27%]
backend/tests/test_deployment_rules.py::test_t7_leftover_percent_goes_to_first_model PASSED [ 30%]
backend/tests/test_deployment_checks.py::test_v1_valid_forms_pass PASSED [ 32%]
backend/tests/test_deployment_checks.py::test_v2_model_and_version_needed PASSED [ 34%]
backend/tests/test_deployment_checks.py::test_v3_endpoint_name PASSED    [ 37%]
backend/tests/test_deployment_checks.py::test_v4_region_must_match PASSED [ 39%]
backend/tests/test_deployment_checks.py::test_v5_machine_type_needs_a_price PASSED [ 41%]
backend/tests/test_deployment_checks.py::test_v6_min_replicas_at_least_one PASSED [ 44%]
backend/tests/test_deployment_checks.py::test_v7_autoscaling_off_max_equals_min PASSED [ 46%]
backend/tests/test_deployment_checks.py::test_v8_autoscaling_on_max_above_min PASSED [ 48%]
backend/tests/test_deployment_checks.py::test_v9_target_cpu_only_checked_with_autoscaling PASSED [ 51%]
backend/tests/test_deployment_checks.py::test_v10_accelerator_needs_a_price PASSED [ 53%]
backend/tests/test_deployment_checks.py::test_v11_accelerator_only_on_n1 PASSED [ 55%]
backend/tests/test_deployment_checks.py::test_v12_accelerator_count PASSED [ 58%]
backend/tests/test_deployment_checks.py::test_v13_traffic_split_range PASSED [ 60%]
backend/tests/test_deployment_checks.py::test_v14_service_account_email PASSED [ 62%]
backend/tests/test_deployment_rows.py::test_r1_iris_one_deployed_model PASSED [ 65%]
backend/tests/test_deployment_rows.py::test_r2_churn_two_deployed_models PASSED [ 67%]
backend/tests/test_deployment_rows.py::test_r3_endpoint_with_no_model_is_free PASSED [ 69%]
backend/tests/test_deployment_rows.py::test_r4_cost_per_endpoint PASSED  [ 72%]
backend/tests/test_deployment_rows.py::test_r5_unknown_machine_type_has_no_price PASSED [ 74%]
backend/tests/test_deployment_rows.py::test_seconds_since_no_time PASSED [ 76%]
backend/tests/test_deployments_api.py::test_a1_list_deployments_with_cost PASSED [ 79%]
backend/tests/test_deployments_api.py::test_a2_deploy_form_options PASSED [ 81%]
backend/tests/test_deployments_api.py::test_a3_deploy_to_new_endpoint PASSED [ 83%]
backend/tests/test_deployments_api.py::test_a4_deploy_to_existing_endpoint_shares_traffic PASSED [ 86%]
backend/tests/test_deployments_api.py::test_a5_new_endpoint_needs_100_percent PASSED [ 88%]
backend/tests/test_deployments_api.py::test_a6_unknown_version PASSED    [ 90%]
backend/tests/test_deployments_api.py::test_a7_machine_without_price PASSED [ 93%]
backend/tests/test_deployments_api.py::test_a8_operation_status PASSED   [ 95%]
backend/tests/test_deployments_api.py::test_a9_text_replica_count_is_422 PASSED [ 97%]
backend/tests/test_deployments_api.py::test_a10_existing_empty_endpoint PASSED [100%]
============================== 43 passed in 2.62s ==============================
```

`npm --prefix frontend run lint` (run at `0224cbc` on 3 Nov, after the last frontend change)
```
> frontend@0.0.0 lint
> oxlint
```
Exit code 0 (oxlint prints nothing when there is nothing to report).

`npm --prefix frontend run build` (same commit)
```
dist/assets/index-sjGkZuet.js  899.84 kB │ gzip: 267.74 kB
✓ built in 783ms
```
Exit code 0, with the same Recharts chunk-size warning (a warning, not a failure). The bundle has
grown part by part: 848 kB on 30 Oct, 853 kB (3b), 866 kB (4a), about 876 kB before Part 5, 879.52 kB
after the dashboard (`2fa55d9`), 899.65 kB after the deploy form (`2ddc371`), **899.84 kB** now.

**curl.** No backend file changed after `ad31cad` (`git diff --stat ad31cad 0224cbc -- backend`
is empty), so these checks from 3 Nov describe the current backend:
| Command | Where | HTTP | Key fields in the JSON |
|---|---|---|---|
| `curl -s http://localhost:8001/api/deployments` (first try) | temporary uvicorn :8001, real mode, after `ad31cad` | 502 | ``{"detail": "Could not list endpoints from Vertex AI: 503 Getting metadata from plugin failed with error: Reauthentication is needed. Please run `gcloud auth application-default login` to reauthenticate."}`` (the same 502 for `/options`); fixed by refreshing ADC (Part 5 Problems) |
| `curl -s http://localhost:8001/api/deployments` | same, after the ADC refresh | 200 | `{"region": "asia-south1", "currency": "USD", "deployments": [], "endpoint_costs": []}` (no endpoints yet) |
| `curl -s http://localhost:8001/api/deployments/options` | same | 200 | region asia-south1, USD, `logging_dataset` endpoint_logs, default service account `mlops-pipeline-sa@…`; machines e2-standard-2 0.0925584, e2-standard-4 0.1851168, n1-standard-2 0.129, n1-standard-4 0.258; `["NVIDIA_TESLA_T4"]`, `[1, 2, 4]`; models `lgbm-iris` "LightGBM iris" versions 1 `["v1"]`, 2 `["v2", "default"]` and `iris-classifier` versions 1 `["v1"]`, 2 `["v2", "default"]` |
| `curl -s http://localhost:8000/api/deployments` | :8000, real mode, after `2fa55d9` | 200 | `{"region": "asia-south1", "currency": "USD", "deployments": [], "endpoint_costs": []}` |
| `curl -s http://localhost:8000/api/deployments/options` | :8000, **mock mode**, after `2ddc371` | 200 | 3 models (`iris-classifier`, `churn-xgb`, `lgbm-iris`), 4 machine types |
| `curl -s -X POST http://localhost:8000/api/deployments -H 'Content-Type: application/json' -d '<the form's default body>'` | :8000, **mock mode** (no cloud call), after `2ddc371` | 200 | `{"status": "DEPLOYING", "model_name": "iris-classifier", "version_id": "2", "endpoint_name": "iris-classifier-endpoint", "endpoint_id": "mock-new-endpoint", "endpoint_created": true, "operation_id": "mock-operation", "traffic_split": {"0": 100}, "request_response_logging": false}`; the poll `GET …/operations/mock-new-endpoint/mock-operation` → `{"done": true, "error": null}` |

No `POST` was ever sent to the real backend by Claude Code (it would create an endpoint and start a
paid deployment); the real deploy was Rohit's piece 7 on 3 Nov ([6.4](#64-checks-i-ran-myself-cloud) items 32–37).

**Re-run for the piece 7 notes update (3 Nov 2026, about 17:57 IST, commit `0224cbc`; no code
changed since).** `.venv/bin/pytest backend sdk -q` → `172 passed, 14 warnings in 5.23s` (the same
14 warnings). `npm --prefix frontend run lint` → oxlint, no warnings or errors (exit 0). On :8000 in
real mode, after the piece 7 clean-up: `curl -s http://localhost:8000/api/deployments` → 200
`{"region":"asia-south1","currency":"USD","deployments":[],"endpoint_costs":[]}` (the portal agrees
with "Listed 0 items."); `curl -s http://localhost:8000/api/deployments/options` → 200, `lgbm-iris`
and `iris-classifier` versions 1–2, the four machine types.

**Fresh outputs for Part 6 (3 Nov 2026, about 23:25 IST, commit `a43239f`)**
**Where:** the laptop's own `.venv` (Python 3.11.17, `google-cloud-monitoring` 2.32.0 installed for
Part 6) with the real `config.yaml` present (the tests use mock mode or fixed values; no Google
calls in pytest).

`.venv/bin/pytest backend sdk -q` (last lines)
```
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
196 passed, 14 warnings in 4.63s
```
The same 14 warnings as before, none from our code.

`.venv/bin/pytest backend/tests/test_deployment_rules.py backend/tests/test_deployment_rows.py backend/tests/test_endpoints_api.py -v -p no:warnings` (the 24 new tests; the files' older tests also pass, 43 in total)
```
backend/tests/test_deployment_rules.py::test_u1_last_model_needs_no_split PASSED [ 32%]
backend/tests/test_deployment_rules.py::test_u2_other_model_takes_everything PASSED [ 34%]
backend/tests/test_deployment_rules.py::test_u3_remaining_models_keep_their_ratio PASSED [ 37%]
backend/tests/test_deployment_rules.py::test_u4_leftover_percent_goes_to_first_model PASSED [ 39%]
backend/tests/test_deployment_rules.py::test_u5_equal_models_stay_equal PASSED [ 41%]
backend/tests/test_deployment_rules.py::test_u6_remaining_all_zero_share_equally PASSED [ 44%]
backend/tests/test_deployment_rules.py::test_u7_equal_shares_leftover_to_first PASSED [ 46%]
backend/tests/test_deployment_rules.py::test_u8_removing_zero_percent_model_keeps_split PASSED [ 48%]
backend/tests/test_deployment_rules.py::test_u9_unknown_model_is_refused PASSED [ 51%]
backend/tests/test_deployment_rows.py::test_p1_counts_summed_per_model PASSED [ 67%]
backend/tests/test_endpoints_api.py::test_e1_one_model_endpoint PASSED   [ 69%]
backend/tests/test_endpoints_api.py::test_e2_two_models_split_after_undeploy PASSED [ 72%]
backend/tests/test_endpoints_api.py::test_e3_empty_endpoint_can_be_deleted PASSED [ 74%]
backend/tests/test_endpoints_api.py::test_e4_unknown_endpoint PASSED     [ 76%]
backend/tests/test_endpoints_api.py::test_e11_id_must_be_digits PASSED   [ 79%]
backend/tests/test_endpoints_api.py::test_details_without_prediction_counts PASSED [ 81%]
backend/tests/test_endpoints_api.py::test_e5_undeploy_sends_new_split PASSED [ 83%]
backend/tests/test_endpoints_api.py::test_e6_undeploy_name_is_case_sensitive PASSED [ 86%]
backend/tests/test_endpoints_api.py::test_e7_undeploy_unknown_model PASSED [ 88%]
backend/tests/test_endpoints_api.py::test_e8_delete_refused_while_models_deployed PASSED [ 90%]
backend/tests/test_endpoints_api.py::test_e9_delete_empty_endpoint PASSED [ 93%]
backend/tests/test_endpoints_api.py::test_e10_delete_wrong_name PASSED   [ 95%]
backend/tests/test_endpoints_api.py::test_e12_undeploy_id_must_be_digits PASSED [ 97%]
backend/tests/test_endpoints_api.py::test_e13_delete_needs_confirm_name PASSED [100%]
============================== 43 passed in 3.10s ==============================
```

`npm --prefix frontend run lint` (same commit)
```
> frontend@0.0.0 lint
> oxlint
```
Exit code 0.

`npx --prefix frontend vite build frontend --outDir /tmp/endpoint-build-check` (same commit; the
output folder is outside the repo)
```
../../../tmp/endpoint-build-check/assets/index-D83Tz15D.js  910.05 kB │ gzip: 270.01 kB
✓ built in 977ms
```
Exit code 0 with the Recharts chunk-size warning; **910.05 kB** (899.84 kB at `0224cbc`).

**curl** (3 Nov, temporary uvicorn on :8001 in **real mode**, `config.yaml` unchanged, 0 endpoints
in the project at the time; stopped afterwards). Only IDs that don't exist were used, so nothing
could be removed.
| Command | Commit | HTTP | JSON |
|---|---|---|---|
| `curl -s http://localhost:8001/api/endpoints/123` (first try) | before the fix in `3863e6a` | 500 | `Internal Server Error` (`KeyError: 'displayName'`, Part 6 Problems) |
| `curl -s http://localhost:8001/api/endpoints/123` | `3863e6a` | 404 | `{"detail":"Endpoint not found: 123"}` |
| `curl -s http://localhost:8001/api/endpoints/abc` | `3863e6a` | 400 | `{"detail":"Not a valid endpoint ID"}` |
| `curl -s -X DELETE "http://localhost:8001/api/endpoints/123?confirm_name=x"` | `3ea4e3d` | 404 | `{"detail":"Endpoint not found: 123"}` |
| `curl -s -X DELETE "http://localhost:8001/api/endpoints/123/deployed-models/456?confirm_name=x"` | `3ea4e3d` | 404 | `{"detail":"Endpoint not found: 123"}` (the endpoint is checked first) |
| `curl -s -X DELETE "http://localhost:8001/api/endpoints/abc?confirm_name=x"` | `3ea4e3d` | 400 | `{"detail":"Not a valid endpoint ID"}` |

Claude Code never sent an undeploy or delete for a real endpoint; those were Rohit's real check
from the portal ([6.4](#64-checks-i-ran-myself-cloud) items 38–41).

**Fresh outputs for Part 7 (4 Nov 2026, about 13:40 IST, commit `35d664b`)**
**Where:** the laptop's own `.venv` (Python 3.11.17) with the real `config.yaml` present (the tests
use mock mode; no Google calls in pytest).

`.venv/bin/pytest backend sdk -q` (last lines)
```
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
197 passed, 14 warnings in 3.57s
```
The same 14 warnings as before, none from our code. The no-ADC run
(`env -u GOOGLE_APPLICATION_CREDENTIALS CLOUDSDK_CONFIG=<empty folder> .venv/bin/pytest backend sdk -q`,
at `6390423`) also gave `197 passed, 14 warnings`.

`.venv/bin/pytest backend/tests/test_mock_mode.py -v -p no:warnings` (the new test)
```
backend/tests/test_mock_mode.py::test_every_read_route_works_without_credentials PASSED [100%]
============================== 1 passed in 2.71s ===============================
```

`npm --prefix frontend run lint`
```
> frontend@0.0.0 lint
> oxlint
```
Exit code 0.

`npm --prefix frontend run build` (into the git-ignored `frontend/dist`)
```
dist/assets/index-D83Tz15D.js  910.05 kB │ gzip: 270.01 kB
✓ built in 765ms
```
Exit code 0 with the Recharts chunk-size warning; same size as Part 6.

**curl** (4 Nov, at `6390423`, temporary uvicorn on :8001 with the real `config.yaml` and a fresh
`frontend/dist`; these routes make no cloud call; stopped afterwards)
| Command | HTTP | Output |
|---|---|---|
| `curl -s http://localhost:8001/api/health` | 200 | `{"status":"ok","project_id":"<PROJECT_ID>","region":"asia-south1","use_mock_data":false}` |
| `curl -s -o /dev/null -w "%{http_code} %{content_type}\n" http://localhost:8001/` | 200 | `200 text/html; charset=utf-8` |
| `curl -s http://localhost:8001/ \| head -c 300` | 200 | `<!doctype html> <html lang="en"> … <title>MLOps Portal</title> …` (index.html) |
| `curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8001/api/does-not-exist` | 404 | `404` (the mount doesn't swallow unknown `/api` paths) |
| `curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8001/docs` | 200 | `200` |

**`MLOPS_CONFIG` override** (4 Nov, at `7cba84d`)
```
$ MLOPS_CONFIG=<repo>/config.example.yaml .venv/bin/python -c "import sys; sys.path.insert(0,'backend'); import config; print(config.CONFIG_PATH, config.settings['project_id'])"
<repo>/config.example.yaml your-project-id
```

**YAML check of `.gitlab-ci.yml`** (committed file, `88c0e7a`)
```
['lint', 'test'] ['frontend', 'backend-tests']
```

**Fresh outputs for Part 1d (4 Nov 2026, about 16:47 IST, commit `327313f`)**
**Where:** the laptop's own `.venv` (Python 3.11.17) with the real `config.yaml` present (the tests
use mock mode; no Google calls in pytest).

`.venv/bin/pytest backend sdk -q` (last lines)
```
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
200 passed, 14 warnings in 3.61s
```

`.venv/bin/pytest backend/tests/test_pipeline_graph.py -v -p no:warnings` (the new tests)
```
backend/tests/test_pipeline_graph.py::test_g1_dependencies_from_pipeline_spec PASSED [ 33%]
backend/tests/test_pipeline_graph.py::test_g2_no_pipeline_spec_gives_empty_map PASSED [ 66%]
backend/tests/test_pipeline_graph.py::test_g3_mock_api_tasks_have_depends_on PASSED [100%]
============================== 3 passed in 2.63s ===============================
```

`npm --prefix frontend run lint`
```
> frontend@0.0.0 lint
> oxlint
```
Exit code 0.

**Real read-only checks** (4 Nov, at `cdda664`; free reads, no cost)
Print-only script (scratchpad, run from `backend/` with `PYTHONPATH=.`) on the company run
`sample-training-pipeline-20261028160441`, `pipelineSpec.root.dag.tasks.<task>.dependentTasks`:
```
train-model -> ['load-data']
load-data -> None
save-model -> ['train-model']
```
Temporary uvicorn on :8001 with the real `config.yaml` (stopped afterwards):
`curl -s http://localhost:8001/api/pipelines/sample-training-pipeline-20261028160441`, each task's
`task_name`, `status`, `depends_on`:
```
load-data SUCCEEDED []
train-model FAILED ['load-data']
save-model NOT_TRIGGERED ['train-model']
```

**Fresh outputs for Part 1e (4 Nov 2026, about 17:50 IST, commit `6bc951f`)**
**Where:** pytest summary from the laptop's own `.venv` (Python 3.11.17, run by Rohit); the
per-test list and lint from Claude's remote shell (a throwaway Python 3.11.16 venv from
`backend/requirements.txt`, because the laptop `.venv`'s interpreter link isn't reachable there).
No Google calls in pytest.

`.venv/bin/pytest backend sdk -q` (laptop, last lines; the 14 warnings are 13 Google
"Python 3.11 support ends 2027-10-24" FutureWarnings and the Starlette `httpx` deprecation)
```
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
210 passed, 14 warnings in 5.56s
```

`pytest backend/tests/test_pipelines.py -v -p no:warnings` (the new tests)
```
backend/tests/test_pipelines.py::test_p1_last_part PASSED                [ 10%]
backend/tests/test_pipelines.py::test_p2_short_status PASSED             [ 20%]
backend/tests/test_pipelines.py::test_p3_duration_seconds PASSED         [ 30%]
backend/tests/test_pipelines.py::test_p4_work_out_trigger_type PASSED    [ 40%]
backend/tests/test_pipelines.py::test_p5_job_to_dict_full_run PASSED     [ 50%]
backend/tests/test_pipelines.py::test_p6_job_to_dict_run_not_started PASSED [ 60%]
backend/tests/test_pipelines.py::test_p7_task_that_never_ran PASSED      [ 70%]
backend/tests/test_pipelines.py::test_p8_task_that_ran PASSED            [ 80%]
backend/tests/test_pipelines.py::test_p9_oldest_first PASSED             [ 90%]
backend/tests/test_pipelines.py::test_p10_machine_type_of PASSED         [100%]
============================== 10 passed in 2.87s ==============================
```

`npm --prefix frontend run lint`
```
> frontend@0.0.0 lint
> oxlint

Found 0 warnings and 0 errors.
Finished in 117ms on 37 files with 104 rules using 2 threads.
```
curl: not re-run (no app code changed).

**Fresh outputs for Part 2c (4 Nov 2026, about 19:26 IST, test IDs renamed after `cad776e`)**
**Where:** the laptop's own `.venv` (Python 3.11.17) with the real `config.yaml` present. No
Google calls in pytest.

`.venv/bin/pytest backend sdk -q` (last lines)
```
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
213 passed, 14 warnings in 4.02s
```

`pytest backend/tests/test_costs.py backend/tests/test_pipelines.py -v -p no:warnings` (new and changed tests)
```
backend/tests/test_costs.py::test_c12_step_with_its_own_50_gb_disk PASSED [ 41%]
backend/tests/test_costs.py::test_c13_gpu_step_with_no_disk_uses_default_disk PASSED [ 45%]
backend/tests/test_costs.py::test_c14_disk_type_with_no_price_counts_as_zero PASSED [ 50%]
backend/tests/test_pipelines.py::test_p7_task_that_never_ran PASSED      [ 87%]
backend/tests/test_pipelines.py::test_p8_task_that_ran PASSED            [ 91%]
backend/tests/test_pipelines.py::test_p10_machine_spec_of PASSED         [100%]
============================== 24 passed in 2.74s ==============================
```

`npm --prefix frontend run lint`
```
> frontend@0.0.0 lint
> oxlint
```

**Real read-only check** (4 Nov, at `8c04f92`, temporary uvicorn on :8001 in real mode; free reads)
`/api/pipelines/sample-training-pipeline-20261028160441` steps:
```
load-data   e2-highmem-2 None 0 pd-ssd 100
train-model e2-highmem-2 None 0 pd-ssd 100
save-model  None         None 0 None   None
```
`/api/costs/sample-training-pipeline-20261028160441`, before and after 2c (identical):
estimated 0.07032486, compute 0.06207694, accelerator 0, storage 0.00824792; steps 0.03147519,
0.00884967, 0.

**Fresh outputs for Part 8a (6 Nov 2026, about 17:43 IST, at `bb5686b`)**
**Where:** the laptop's own `.venv` (Python 3.11.17) with the real `config.yaml` (`use_mock_data: false`
at the time of the curl checks). No Google calls in pytest.

`.venv/bin/pytest backend sdk -q` (last line)
```
220 passed, 14 warnings in 4.10s
```

The seven new test cases by name (`pytest ... -v -p no:warnings`)
```
backend/tests/test_pipelines.py::test_p11_unknown_or_badly_written_job_id_is_404[error0] PASSED [ 14%]
backend/tests/test_pipelines.py::test_p11_unknown_or_badly_written_job_id_is_404[error1] PASSED [ 28%]
backend/tests/test_billing.py::test_t13_query_is_limited_to_the_portal_project PASSED [ 42%]
backend/tests/test_model_files.py::test_read_capped_stops_one_byte_over_the_limit PASSED [ 57%]
backend/tests/test_custom_models_api.py::TestCustomModelsApi::test_oversized_predictor_is_400 PASSED [ 71%]
backend/tests/test_costs.py::test_compare_with_zero_actual_cost_has_no_percentage PASSED [ 85%]
backend/tests/test_endpoints_api.py::test_monitoring_error_gives_none_and_is_printed PASSED [100%]
======================= 7 passed, 9 deselected in 2.88s ========================
```

`npm --prefix frontend run lint`
```
> frontend@0.0.0 lint
> oxlint
```
(exit code 0; `vite build` also ran once after the chip: built in about 1 s.)

**Real-mode curl checks** (uvicorn on :8000 with `--reload`, free read calls; `/api/health` → `use_mock_data` false)
```
GET /api/pipelines                 -> 200 (5 real runs; the mock list has 3)
GET /api/pipelines/JOB_ID          -> 404 {"detail":"Pipeline run not found: JOB_ID"}   (502 before e6e2c45)
GET /api/costs/JOB_ID              -> 404
GET /api/endpoints/abc             -> 400
```
Mock-mode comparison done before the fixes (audit, 6 Nov): different IDs gave different responses on
the pipeline-details, cost, log and endpoint routes; query parameters such as `?status=FAILED` are not
read by any list route (filtering is in the browser).

**Fresh outputs for Part 9 (12 Nov 2026, about 20:40 IST, at `37bbfbc`)**
**Where:** the laptop's own `.venv` (Python 3.11.17) with the real `config.yaml` (`use_mock_data: false`), uvicorn on :8000. No Google calls in pytest.

`.venv/bin/pytest backend sdk -q` (last line)
```
235 passed, 14 warnings in 4.61s
```

The 15 new tests by name (`pytest backend/tests/test_run_store.py backend/tests/test_run_sync.py -v -p no:warnings`)
```
backend/tests/test_run_store.py::test_save_and_read_back PASSED          [  6%]
backend/tests/test_run_store.py::test_saving_a_run_again_replaces_it PASSED [ 13%]
backend/tests/test_run_store.py::test_data_survives_closing_the_file PASSED [ 20%]
backend/tests/test_run_store.py::test_pagination PASSED                  [ 26%]
backend/tests/test_run_store.py::test_filters PASSED                     [ 33%]
backend/tests/test_run_store.py::test_unfinished_runs_and_newest_time PASSED [ 40%]
backend/tests/test_run_store.py::test_cost_per_pipeline PASSED           [ 46%]
backend/tests/test_run_sync.py::test_first_refresh_stores_every_run PASSED [ 53%]
backend/tests/test_run_sync.py::test_finished_run_is_not_fetched_again_and_unfinished_is_updated PASSED [ 60%]
backend/tests/test_run_sync.py::test_loading_pages_makes_zero_vertex_ai_calls PASSED [ 66%]
backend/tests/test_run_sync.py::test_bad_page_size_is_rejected PASSED    [ 73%]
backend/tests/test_run_sync.py::test_vertex_error_on_refresh_is_502 PASSED [ 80%]
backend/tests/test_run_sync.py::test_mock_mode_uses_sample_runs_and_no_file PASSED [ 86%]
backend/tests/test_run_sync.py::test_refresh_saves_the_same_estimate_as_the_formula PASSED [ 93%]
backend/tests/test_run_sync.py::test_mock_cost_per_pipeline_matches_the_per_run_costs PASSED [100%]
============================== 15 passed in 3.03s ==============================
```

`npm --prefix frontend run lint` and `npm --prefix frontend run build`
```
> frontend@0.0.0 lint
> oxlint
exit=0
dist/assets/index-BCP6oSGY.js  952.18 kB │ gzip: 284.74 kB
✓ built in 887ms
```

**Real-mode curl checks** (free reads; the Refresh POST only reads from Vertex AI and writes the local `runs.db`)
```
GET  /api/health                            -> 200 {"status":"ok","project_id":"<PROJECT_ID>","region":"asia-south1","use_mock_data":false}
GET  /api/pipelines                         -> 200 (5 runs, from runs.db)
GET  /api/pipeline-runs?page=0&page_size=2  -> 200 {"runs":[2 rows],"total":5,"page":0,"page_size":2}
GET  /api/pipeline-runs?page_size=0         -> 422 "Input should be greater than or equal to 1"
GET  /api/cost-per-pipeline                 -> 200 {"currency":"USD","pipelines":[{"pipeline_name":"sample-training-pipeline","runs":5,"runs_without_estimate":0,"total_cost":0.35576577777777774,"average_cost":0.07115315555555554}]}
POST /api/pipeline-runs/refresh             -> {"new_runs":0,"updated_runs":0,"skipped_finished":5,"vertex_calls":1}
```
uvicorn terminal during that Refresh (counter 19 → 20; nothing printed for the GETs):
```
[Vertex AI call #20] PipelineJob.list filter=create_time>"2026-10-31T07:25:41.931419Z"
[Refresh] {'new_runs': 0, 'updated_runs': 0, 'skipped_finished': 5, 'vertex_calls': 1}
```
Earlier the same day (9b, empty database): first Refresh `{"new_runs":5,"updated_runs":0,"skipped_finished":0,"vertex_calls":19}`;
the pages, filters, picker list, details and cost routes then left the counter at 19.
9c, each stored estimate against `/api/costs/<JOB_ID>` (all "same"): 0.0734636611, 0.07747435, 0.0708044, 0.0703248611, 0.0636985056; sum 0.3557657778.

**Fresh outputs for the Part 9 follow-up (13 Nov 2026, about 12:30 IST, at `b4aa36e`)**
**Where:** the laptop's `.venv` with the real `config.yaml` (`use_mock_data: false`), uvicorn on :8000, after the 30 runs.

`.venv/bin/pytest backend sdk -q` (last line) and the SY tests by name
```
236 passed, 14 warnings in 4.51s
backend/tests/test_run_sync.py::test_run_created_in_the_same_second_is_not_skipped PASSED
============================== 9 passed in 3.13s ===============================   (test_run_sync.py)
```

**Fresh outputs for SY10 (13 Nov 2026, at `b258bf8`)**
**Where:** the laptop's `.venv`; uvicorn was not running, so no curl this time (the change is a test only, no route changed).
```
.venv/bin/pytest backend/tests/test_run_sync.py -q   → 10 passed, 14 warnings in 4.01s
.venv/bin/pytest backend sdk -q                      → 237 passed, 14 warnings in 3.93s
npm run lint (frontend/)                             → oxlint, no warnings or errors
```

`npm run lint` (inside `frontend/`)
```
> frontend@0.0.0 lint
> oxlint
exit=0
```

**Real-mode curl checks**
```
GET  /api/health                            -> 200 {"status":"ok","project_id":"<PROJECT_ID>","region":"asia-south1","use_mock_data":false}
GET  /api/pipelines                         -> 200 (35 runs, from runs.db)
GET  /api/pipeline-runs?page=0&page_size=2  -> 200 (2 rows, newest churn-prediction-pipeline-20261113120955)
GET  /api/pipeline-runs?page_size=0         -> 422 "Input should be greater than or equal to 1"
GET  /api/cost-per-pipeline                 -> 200 (7 pipelines, table in 6.4 item 50)
POST /api/pipeline-runs/refresh             -> {"new_runs":0,"updated_runs":0,"skipped_finished":35,"vertex_calls":1}
```
That Refresh asked `PipelineJob.list filter=create_time>="2026-11-13T06:40:01.758580Z"` (the newest stored run's time).

### 6.3 Checks per part
"re-run 30 Oct" = run again for these notes (6.2). Other entries are from Rohit's notes
(from build plan); their outputs were not saved in the repo.
| Part | Automated test (pytest) | Lint / build | curl | Manual browser check | Real GCP run |
|---|---|---|---|---|---|
| 0a | none | n/a (no frontend yet) | n/a | Resources confirmed in the Console (from build plan) | `setup.sh` on the trial: 7 APIs + IAM API, bucket, Docker repo, `mlops-pipeline-sa` with its roles (from build plan); see 6.4 items 1–3 |
| 0b | none | lint 0 warnings / 0 errors (re-run 30 Oct) | `/api/health` 200 (re-run 30 Oct) | Project ID shown in the top bar, sections switch without reload, "Backend not reachable" when the backend is stopped (from build plan) | n/a |
| 0c | none | n/a | n/a | Runs visible in Vertex AI → Pipelines (from build plan) | 5 trial runs (4 SUCCEEDED, 1 FAILED with `--fail`), 4 company runs on 28 Oct (3 SUCCEEDED, 1 FAILED); `model.pkl` (999 bytes) in the bucket (from build plan); see 6.4 items 5–7 |
| 0d | none | n/a | `/api/health` → the company project; `/api/pipelines` → the company runs with run_id = billing label, service account = `mlops-pipeline-sa`, trigger Manual (from build plan) | n/a | `setup.sh` on the company project; bucket-only storage role checked with `buckets get-iam-policy`; project roles applied by the owner and verified (from build plan); see 6.4 items 3–4 |
| 0e | none (rules only) | n/a | n/a | n/a | n/a |
| 1a | none (see 6.5) | lint clean (from build plan; re-run 30 Oct) | `/api/pipelines`: 5 trial runs newest first (from build plan); 3 mock runs (re-run 30 Oct) | Real runs in IST, table scrolls sideways, backend stopped → red alert, mock mode → 3 rows (from build plan) | Read calls on real runs only |
| 1b | none (frontend) | lint clean (from build plan; re-run 30 Oct) | no backend change | Status filter, search `TRAIN` / `xyz`, dates 20–22 Oct, sort, no requests while typing, Refresh error and recovery, on mock and on 5 trial runs (from build plan) | n/a |
| 1c | none written in 1c; A10 and A4 (added in 2a) touch the details route | lint clean at every step (from build plan) | Details of the company FAILED run: NOT_TRIGGERED step with null machine / link, whole-second `%2F` ranges (from build plan); 3 mock details + 404 (re-run 30 Oct) | Dialog: parameters, tasks, runtimes, Esc / Close / outside click, another run shows its own data, backend stopped → red alert, mock RUNNING run (from build plan) | Cloud Logging links opened in the Console with the run's time window; `Deliberate` search finds the ValueError (from build plan) |
| 2a | C1–C11, A1–A5, A10 (17 at the time; all pass, re-run 30 Oct) | lint clean, `vite build` OK (from build plan) | Live route on the real company runs = hand values to 8 decimals: $0.07032486 and $0.07080440 (from build plan); 3 mock cost routes (re-run 30 Oct) | Cards and per-step table on the real runs, no console errors (from build plan) | No new runs (free read calls only) |
| 2b | B1–B12, A6–A9, A11–A14 (37 in total; all pass, re-run 30 Oct) | lint clean; build OK with the chunk warning, 848 kB at the time (from build plan; re-run 30 Oct; ~900 kB now, see 6.2 Part 5) | Temporary uvicorn on :8001 (from build plan); mock costs + trends + 404 (re-run 30 Oct) | Mock exact-cost screens, both CSVs captured in-page, live company screen shows the "not configured" alert (from build plan) | `bq` run of the exact `BILLING_QUERY` on the trial export → 4 rows; portal pointed at the trial export → +64.91% (from build plan); see 6.4 items 8–10 |
| 3a | S1–S16 (53 in total with `backend`; all pass, 31 Oct) | lint clean, no frontend change (31 Oct) | not run on 31 Oct (uvicorn not running; no backend change) | Details dialog on the running 31 Oct run: PENDING steps listed with "-", `log_level` DEBUG in the parameters (31 Oct) | Compile + spec check of `sample_pipeline.json` (31 Oct); one real `--fail --debug` run, 5 SDK lines read back with `gcloud logging read` (31 Oct); see 6.4 items 12–13 |
| 3b | L1–L12, A1–A7 (logs) (72 in total; all pass, 1 Nov) | lint clean and build OK after every frontend piece; fresh lint + build 1 Nov | Real route on a temporary uvicorn :8001 after `21faff2` (169 entries) and before / after `ff2c2da` (9.07 / 6.92 s → 5.42 / 4.33 s); real-mode curl on :8000 (1 Nov, 6.2) | Built-in browser 1366×900: rows, chips, filters, run switch, payload dialog, Cost Analysis after the `RunPicker` move, no console errors (1 Nov); filter numbers checked in node with the real `filterEntries` on the real entries | `gcloud logging read` of the run's filter → 169 entries, same as the portal; "Open in Cloud Logging" → Logs Explorer with the same query and the same 169 results and counts (1 Nov); see 6.4 items 14–15 |
| 4a | MF1–MF10, MM1–MM12, MA1–MA8 (102 in total; all pass, 1 Nov) | lint clean after every piece; build OK (1 Nov) | Temporary uvicorn :8001 in real mode after `4442488`: empty list, 400 for a renamed text file before any cloud call; real-mode curl on :8000 after the registrations: one row, v2 default (1 Nov, 6.2) | Built-in browser 1366×900 in mock mode: 2 mock models, v2 with 2 DONE + 3 SKIPPED and every metadata row, v1 409, four 400 messages, no console errors (1 Nov) | Real v1 and v2 registrations of the 999-byte sample and the 409 for v1 again, checked with `gcloud ai models describe` / `list-version` and `gcloud storage ls` / `cat` (1 Nov); see 6.4 items 16–19 |
| 4b | CF1–CF10, CI1–CI5, CB1–CB3, CA1–CA9; MA1–MA2 updated (129 in total; all pass, 3 Nov) | lint clean after every piece; `vite build` OK after the UI piece (2 Nov) | Temporary uvicorn :8001 in real mode after `b69cff8`: 400 "predictor.py has a syntax error" before any cloud call, same list as :8000; real-mode curl on :8000 after the registrations: `lgbm-iris` v2 default on the v1 image (3 Nov, 6.2) | Mock-mode browser check of the method switch and Method 2 screens was left to the chat after `8389536` (outputs not saved here) | Local Docker run of the sample image; unpinned requirements → 400; v1 built by Cloud Build (64 s), v2 with own image, v1 again → 409, each checked with `gcloud`; the pre-fix 404 / clean-up race (2–3 Nov); see 6.4 items 20–27 |
| 5 | P1–P6, T1–T7, V1–V14, R1–R5 + `seconds_since`, A1–A10 (deploy) (172 in total; all pass, 3 Nov, `0224cbc`) | lint clean after every frontend piece; `vite build` OK, 899.84 kB with the Recharts warning (3 Nov, `0224cbc`) | Temporary uvicorn :8001 in real mode after `ad31cad`: first 502 (ADC needed reauthentication), then `/api/deployments` → no endpoints and `/options` → `lgbm-iris` and `iris-classifier` versions 1–2 with the four prices; real-mode `/api/deployments` on :8000 after `2fa55d9`; mock-mode options, POST and poll on :8000 after `2ddc371`; real-mode `/api/deployments` → empty again after the piece 7 clean-up (3 Nov, 6.2) | Mock mode, 1366 px, no console errors, after `2ddc371` (from the planning chat): form defaults, new-endpoint deploy turning green, model change resetting the version, `churn-endpoint` at 50% → "3001: 40%, 3002: 10%, this model: 50%", the "must get 100%" error, autoscaling and T4 rules; the two issues found fixed in `0224cbc` | Piece 0 checks (quota, service agent role, 0 endpoints, `endpoint_logs` dataset; 3 Nov; 6.4 items 28–31). Real deploy on 3 Nov (piece 7): `lgbm-iris` v1 to `iris-endpoint` (~20 min), dashboard = P1, `describe`, prediction `[0, 1, 2]`, 1 logging row in BigQuery, `iris-classifier` v2 at 50% (~13 min, dashboard = P2, 50 / 50, both models answering), clean-up → "Listed 0 items."; about $0.10; 6.4 items 32–37 |
| 6 | U1–U9, P1 (predictions), E1–E13 + `endpoint_details` without counts (196 in total; all pass, 3 Nov, `a43239f`) | lint clean after every frontend piece; `vite build` OK, 910.05 kB with the Recharts warning (3 Nov, `a43239f`) | Temporary uvicorn :8001 in real mode with IDs that don't exist: first 500 (lazy `aiplatform.Endpoint`), fixed → 404; DELETE routes 404 / 404 / 400 (3 Nov, 6.2) | Mock mode, from the planning chat (3 Nov, after `a43239f`): list costs, churn dialog, undeploy 3002 with "3001: 100%", wrong case keeps the button off, green after polling, old-endpoint deleted; direct DELETE wrong case 400, iris 409 | Rohit, 3 Nov ~22:00–23:20 IST: two models at 50 / 50, active predictions 15 / 0, both undeployed from the portal, endpoint deleted, `gcloud` → "Listed 0 items."; about $0.12; 6.4 items 38–41 |
| 7 | M1 (197 in total; all pass, 4 Nov, `35d664b`; also with no ADC) | lint clean; `vite build` OK, 910.05 kB (4 Nov) | Temporary uvicorn :8001 with `frontend/dist`: `/api/health` 200, `/` 200 `text/html` (index.html), `/api/does-not-exist` 404, `/docs` 200 (4 Nov, 6.2) | n/a (no UI change) | Rohit, 4 Nov ~13:20: `docker build` 20/20 steps, mock and real container runs, image 567 MB; local CI run in a scratchpad copy of `88c0e7a`: 197 passed, lint, build; 6.4 items 42–44 |
| 1d | G1–G3 (200 in total; all pass, 4 Nov, `327313f`) | lint clean after both pieces (4 Nov) | Temporary uvicorn :8001 in real mode after `cdda664`: the company FAILED run's tasks with `depends_on` (4 Nov, 6.2) | Rohit, 4 Nov, mock FAILED run `demo-training-pipeline-20261021170000`: load-data SUCCEEDED → train-model FAILED → save-model NOT_TRIGGERED | Free read only: a print-only script read `pipelineSpec.root.dag.tasks` of `sample-training-pipeline-20261028160441` (4 Nov, 6.2) |
| 1e | P1–P10 (pipelines) (210 in total; all pass, 4 Nov, `6bc951f`, also on the laptop `.venv` and in GitLab CI pipeline #6539, 6.4 item 46) | lint clean (4 Nov) | n/a (tests only, no app change) | n/a | n/a (no Google calls) |
| 8a | P11 (pipelines), B13, MF11, CA10, C15, E14 (220 in total; all pass, 6 Nov, `bb5686b`) | lint clean; `vite build` OK once, after the chip (6 Nov) | Real mode on :8000: `/api/pipelines` 200 (5 runs), a wrong Job ID → 404 (was 502), wrong endpoint ID → 400 (6 Nov, 6.2) | MOCK DATA chip seen in the built-in browser on `http://localhost:8000/` in mock mode (6 Nov) | Free reads only; GitLab pipeline #6617 on `30e65c3` passed; Rohit's `docker` and `bq` dry-run checks passed (6.4 item 49) |
| 9 | RS1–RS7, SY1–SY8 (235 in total; all pass, 12 Nov, `37bbfbc`); SY9 added in `78cce68` (236; all pass, 13 Nov, `b4aa36e`); SY10 added in `b258bf8` (237; all pass, 13 Nov) | lint clean after every piece; `vite build` OK, 952.18 kB (12 Nov) | Real mode on :8000: empty database 0 calls; first Refresh 19 calls; pages, filters, pickers, details, cost 0 calls; second Refresh 1 call; `/api/cost-per-pipeline` total = sum of the per-run estimates; page size 0 → 422 (12 Nov, 6.2) | Dashboard paging and Refresh line, details dialog, Cost Analysis per-pipeline table in estimate mode (Claude, built-in browser, 12 Nov) | 9a: local compile only (no submit); Rohit's 30 runs on 13 Nov, 35 runs stored, last Refresh 1 call (6.4 item 50) |
### 6.4 Checks I ran myself (cloud)
Rohit ran these in his own terminal (Claude Code never runs gcloud / bq / gsutil). Commands
are taken from his shell history (27–29 Oct 2026), with real values replaced by placeholders:
`<TRIAL_PROJECT_ID>`, `<COMPANY_PROJECT_ID>`, `<BUCKET>` (= `<project>-mlops`),
`<COMPANY_ACCOUNT>`, `<TRIAL_ACCOUNT>`, `<PROJECT_NUMBER>`, `<BILLING_TABLE>` (table ID `<BILLING_TABLE_ID>`), `<RUN_ID>`, `<TASK_ID>`, `<OTHER_BUCKET>`. Commands that create or change something,
or cost money, were **not** re-run; they say "Ran successfully on …" with the evidence to show.
Read-only checks (list / describe / show, dry runs) were re-run by Rohit on 30 Oct 2026 at
about 13:55 IST (repo at `daec022`); their outputs are under **R1–R17**, with real IDs, accounts
and bucket names replaced by placeholders. Items 12–13 (Part 3a) were run on 31 Oct 2026, items 14–15
(Part 3b) and items 16–19 (Part 4a) on 1 Nov 2026, items 20–27 (Part 4b) on 2–3 Nov 2026, items
28–31 (Part 5, piece 0) on 3 Nov 2026; items 32–37 (Part 5, piece 7) have not run yet.

1. **gcloud profiles.**
   History: `gcloud config configurations create company`, `gcloud config configurations rename default --new-name=trial`, `gcloud config set account <COMPANY_ACCOUNT>`, `gcloud config set project <COMPANY_PROJECT_ID>`, `gcloud config set ai/region asia-south1` (27 Oct); `gcloud config configurations activate trial|company`, `gcloud config list`, `gcloud config get project` (27–29 Oct).
   Meant to prove: gcloud points at the intended project and account.
   Ran successfully on 27 Oct (profiles created; switched many times up to 29 Oct). Read-only re-run:
   - R1 `gcloud config configurations list`
     Output (30 Oct 2026, about 13:55 IST):
     ```
     NAME     IS_ACTIVE  ACCOUNT                         PROJECT             COMPUTE_DEFAULT_ZONE  COMPUTE_DEFAULT_REGION
     company  True       <COMPANY_ACCOUNT>  <COMPANY_PROJECT_ID>
     trial    False      <TRIAL_ACCOUNT>           <TRIAL_PROJECT_ID>
     ```
     What it shows: Two profiles: company (active) and trial, each with its own account and project.
   - R2 `gcloud config list`
     Output (30 Oct 2026, about 13:55 IST):
     ```
     [ai]
     region = asia-south1
     [core]
     account = <COMPANY_ACCOUNT>
     disable_usage_reporting = True
     project = <COMPANY_PROJECT_ID>
     [metrics]
     environment = snap_google_cloud_cli_amd64
     ```
     What it shows: Company profile: account, project, `ai/region = asia-south1`.
2. **ADC (credentials for the portal and the pipeline script).**
   History: trial `gcloud auth login`, `gcloud auth application-default login`, `gcloud auth application-default set-quota-project <TRIAL_PROJECT_ID>` (27 Oct, again 29 Oct 23:04 for piece 6); company `gcloud auth login <COMPANY_ACCOUNT> --update-adc --force` (28 Oct 15:51, 29 Oct 10:51 and 23:12). The company's `gcloud auth application-default login` is blocked by Workspace, and the first `--update-adc` without `--force` failed re-authentication (from build plan). Checks: `gcloud auth application-default print-access-token > /dev/null && echo "ADC ok"` (27 and 28 Oct), the tokeninfo e-mail check (28 Oct), `grep -E '"quota_project_id"|"type"' ~/.config/gcloud/application_default_credentials.json` (29 Oct).
   Meant to prove: the Python libraries find credentials with no key file.
   Ran successfully on 27 Oct (trial) and 28 Oct (company); evidence: the portal loads real runs. Read-only re-run:
   - R3 `gcloud auth list`
     Output (30 Oct 2026, about 13:55 IST):
     ```
             Credentialed Accounts
     ACTIVE  ACCOUNT
             <TRIAL_ACCOUNT>
     *       <COMPANY_ACCOUNT>
     
     To set the active account, run:
         $ gcloud config set account `ACCOUNT`
     ```
     What it shows: Both accounts are signed in; the company account is active.
   - R4 `gcloud auth application-default print-access-token > /dev/null && echo "ADC ok"`
     Output (30 Oct 2026, about 13:55 IST):
     ```
     ADC ok
     ```
     What it shows: ADC works (the portal and pipeline script can get a token, no key file).
   - R5 `grep -E '"quota_project_id"|"type"' ~/.config/gcloud/application_default_credentials.json`
     Output (30 Oct 2026, about 13:55 IST):
     ```
       "type": "authorized_user",
     ```
     What it shows: The ADC file is `authorized_user` with no `quota_project_id`: known and harmless (from build plan). Each profile switch printed the matching "quota project" warning.
3. **One-time setup (`setup.sh`).**
   History: `bash setup.sh` on the trial (27 Oct 01:56, the version before 0d took an argument); `bash setup.sh` with no argument and `bash setup.sh <COMPANY_PROJECT_ID>` (27 Oct 23:38, testing the new usage line and prompt); `bash setup.sh <COMPANY_PROJECT_ID>` (28 Oct 14:19, after the owner granted create rights).
   Meant to prove: APIs on, bucket `gs://<BUCKET>`, Docker repo `mlops-repo`, service account `mlops-pipeline-sa`, roles granted (or a clear "not allowed" message).
   Ran successfully on 27 Oct (trial) and 28 Oct (company); evidence: the bucket, `mlops-repo` and `mlops-pipeline-sa` in the Console (Cloud Storage, Artifact Registry, IAM → Service accounts), and the read-only listings in item 4. Not re-run (it creates resources).
4. **What exists, permissions and least-privilege roles.**
   History (0d inspection, 27–28 Oct, with `P=<COMPANY_PROJECT_ID>`): `gcloud projects describe $P --format="value(projectNumber)"`, `gcloud services list --enabled --project=$P`, `gcloud projects get-iam-policy $P --flatten="bindings[].members" --format="table(bindings.role, bindings.members)"` (and filtered to the user's own account), `gcloud storage buckets list --project=$P`, `gcloud iam service-accounts list --project=$P`, `gcloud artifacts repositories list --project=$P`, `bq ls --project_id=$P`, `gcloud resource-manager org-policies describe gcp.resourceLocations --project=$P --effective`, and the `testIamPermissions` API via curl. After setup (28 Oct): `gcloud storage buckets get-iam-policy gs://<BUCKET> --format="table(bindings.role, bindings.members)"` and `gcloud projects get-iam-policy <COMPANY_PROJECT_ID> --flatten="bindings[].members" --filter="bindings.members:mlops-pipeline-sa" --format="value(bindings.role)"`.
   Meant to prove: which permissions the user had (0d), and that the service account has `storage.objectAdmin` on our bucket only plus `aiplatform.user`, `logging.logWriter`, `artifactregistry.reader` on the project.
   Ran successfully on 27–28 Oct. Read-only re-run (company profile):
   - R6 `gcloud services list --enabled --project=$P --format="value(config.name)" | grep -E 'aiplatform|storage|bigquery|logging|artifactregistry|compute|cloudbuild|^iam\.'`
     Output (30 Oct 2026, about 13:55 IST):
     ```
     aiplatform.googleapis.com
     artifactregistry.googleapis.com
     bigquery.googleapis.com
     bigqueryconnection.googleapis.com
     bigquerydatapolicy.googleapis.com
     bigquerydatatransfer.googleapis.com
     bigquerymigration.googleapis.com
     bigqueryreservation.googleapis.com
     bigquerystorage.googleapis.com
     cloudbuild.googleapis.com
     compute.googleapis.com
     iam.googleapis.com
     logging.googleapis.com
     storage-api.googleapis.com
     storage-component.googleapis.com
     storage.googleapis.com
     ```
     What it shows: All the APIs the PRD needs are enabled: aiplatform, artifactregistry, bigquery, cloudbuild, compute, iam, logging, storage.
   - R7 `gcloud storage buckets list --project=$P --format="value(name,location)"`
     Output (30 Oct 2026, about 13:55 IST):
     ```
     <BUCKET>      ASIA-SOUTH1
     <OTHER_BUCKET>  ASIA
     ```
     What it shows: Our bucket is in ASIA-SOUTH1. A second bucket `<OTHER_BUCKET>` (location ASIA) exists in the project; `setup.sh` did not create it and the portal does not use it.
   - R8 `gcloud storage buckets get-iam-policy gs://$P-mlops --format="table(bindings.role, bindings.members)"`
     Output (30 Oct 2026, about 13:55 IST):
     ```
     ROLE                               MEMBERS
     ['roles/storage.legacyBucketOwner', 'roles/storage.legacyBucketReader', 'roles/storage.legacyObjectOwner', 'roles/storage.legacyObjectReader', 'roles/storage.objectAdmin']  [['projectEditor:<COMPANY_PROJECT_ID>','projectOwner:<COMPANY_PROJECT_ID>'], ['projectViewer:<COMPANY_PROJECT_ID>'], ['projectEditor:<COMPANY_PROJECT_ID>', 'projectOwner:<COMPANY_PROJECT_ID>'], ['projectViewer:<COMPANY_PROJECT_ID>'], ['serviceAccount:mlops-pipeline-sa@<COMPANY_PROJECT_ID>.iam.gserviceaccount.com']]
     ```
     What it shows: `roles/storage.objectAdmin` on our bucket goes to `mlops-pipeline-sa` only; the four `legacy…` bindings are Google's defaults for project owners / editors / viewers.
   - R9 `gcloud projects get-iam-policy $P --flatten="bindings[].members" --filter="bindings.members:mlops-pipeline-sa" --format="value(bindings.role)"`
     Output (30 Oct 2026, about 13:55 IST):
     ```
     roles/aiplatform.user
     roles/artifactregistry.reader
     roles/logging.logWriter
     ```
     What it shows: The service account has exactly `aiplatform.user`, `artifactregistry.reader`, `logging.logWriter` at project level, and no project-wide storage role: least privilege confirmed.
   - R10 `gcloud iam service-accounts list --project=$P --format="table(email,displayName)"`
     Output (30 Oct 2026, about 13:55 IST):
     ```
     EMAIL                                                           DISPLAY NAME
     <PROJECT_NUMBER>-compute@developer.gserviceaccount.com              Compute Engine default service account
     mlops-pipeline-sa@<COMPANY_PROJECT_ID>.iam.gserviceaccount.com  MLOps pipeline service account
     ```
     What it shows: `mlops-pipeline-sa` exists; the Compute Engine default service account is Google-managed and not used.
   - R11 `gcloud artifacts repositories list --project=$P --location=asia-south1`
     Output (30 Oct 2026, about 13:55 IST):
     ```
     Listing items under project <COMPANY_PROJECT_ID>, location asia-south1.
     
          ARTIFACT_REGISTRY
     REPOSITORY  FORMAT  MODE                 DESCRIPTION      LOCATION     LABELS  ENCRYPTION          CREATE_TIME          UPDATE_TIME          SIZE (MB)
     mlops-repo  DOCKER  STANDARD_REPOSITORY  Docker images for the MLOps portal  asia-south1          Google-managed key  2026-10-28T14:20:30  2026-10-28T14:20:30  0
     ```
     What it shows: `mlops-repo` (DOCKER, asia-south1) created by `setup.sh` on 28 Oct, still empty (0 MB) until Module 4.
5. **Sample pipeline, normal run.**
   History: `.venv/bin/python pipelines/sample_pipeline.py` on the trial (27 Oct 13:30 and 15:30) and on the company project (28 Oct 16:01). Bash history shows each command once; the build plan records 4 trial successes and 3 company successes.
   Meant to prove: compile + submit works as `mlops-pipeline-sa`; SUCCEEDED runs appear in the dashboard.
   Ran successfully on 27 Oct (trial) and 28 Oct (company); evidence: SUCCEEDED `sample-training-pipeline-…` runs in the portal's Pipeline Dashboard and in Vertex AI → Pipelines, with run ID, `mlops-pipeline-sa` and labels `app=mlops-portal`, `pipeline=sample-training`. Not re-run (paid run).
6. **Sample pipeline, failed run.**
   History: `.venv/bin/python pipelines/sample_pipeline.py --fail` on the trial (27 Oct 15:28). The company's failed run (28 Oct, FAILED, from build plan) has no `--fail` line in the history.
   Meant to prove: a FAILED run with a NOT_TRIGGERED step for the dashboard and details view.
   Ran successfully on 27 Oct (trial) and 28 Oct (company, from build plan); evidence: the FAILED run in the dashboard; its details dialog shows `fail_on_purpose: true`, Train model FAILED, Save model NOT_TRIGGERED, and the "View logs" link finds `ValueError: Deliberate failure`. Not re-run (paid run).
7. **Model file and pipeline outputs in the bucket.**
   History: `gcloud storage ls -l gs://<BUCKET>/models/sample-model/` (27 Oct trial, 28 Oct company), `gcloud storage ls gs://<BUCKET>/pipeline-root/` (27 Oct); while checking the SDK's "bucket squatting" message: `gcloud storage buckets describe gs://<BUCKET>`, `gcloud storage ls --project=<TRIAL_PROJECT_ID>` (27 Oct).
   Meant to prove: `save_model` uploaded `model.pkl`; step outputs land under `pipeline_root`; the bucket belongs to our project.
   Ran successfully on 27 and 28 Oct. Read-only re-run (company bucket):
   - R12 `gcloud storage ls -l gs://$P-mlops/models/sample-model/`
     Output (30 Oct 2026, about 13:55 IST):
     ```
            999  2026-10-28T10:52:12Z  gs://<BUCKET>/models/sample-model/model.pkl
     TOTAL: 1 objects, 999 bytes (999.00B)
     ```
     What it shows: `model.pkl` (999 bytes) uploaded by the Save model step on 28 Oct.
   - R13 `gcloud storage ls gs://$P-mlops/pipeline-root/`
     Output (30 Oct 2026, about 13:55 IST):
     ```
     gs://<BUCKET>/pipeline-root/
     
     gs://<BUCKET>/pipeline-root/:
     gs://<BUCKET>/pipeline-root/
     gs://<BUCKET>/pipeline-root/<PROJECT_NUMBER>/
     ```
     What it shows: Step outputs live under `pipeline-root/<PROJECT_NUMBER>/`.
8. **Billing export table.**
   History: company (28 Oct): `bq ls` and `bq show` on the dataset and table the owner named; every spelling returned Access Denied, and the owner then confirmed the company has no billing export (from build plan). Trial (29 Oct): `bq ls --project_id=<TRIAL_PROJECT_ID> billing_export`, `bq show --format=prettyjson <BILLING_TABLE> | grep -A3 -E '"timePartitioning"|"numRows"|"numBytes"|"location"'`, `bq show --schema --format=prettyjson <BILLING_TABLE>`.
   Meant to prove: the trial table exists, is DAY-partitioned on `_PARTITIONTIME` and has `labels`, `credits`, `currency_conversion_rate`.
   Ran successfully on 29 Oct (trial). Read-only re-run (trial profile, metadata only, free):
   - R14 `bq ls --project_id=$TP billing_export`
     Output (30 Oct 2026, about 13:55 IST):
     ```
                             tableId                         Type    Labels  Time Partitioning   Clustered Fields  
      ----------------------------------------------------- ------- -------- ------------------- ------------------ 
       <BILLING_TABLE_ID>   TABLE  DAY                                   
     ```
     What it shows: The trial billing export table, DAY-partitioned.
   - R15 `bq show --format=prettyjson "$T" | grep -A3 -E '"timePartitioning"|"numRows"|"numBytes"|"location"'`
     Output (30 Oct 2026, about 13:55 IST):
     ```
       "location": "asia-south1",
       "numActiveLogicalBytes": "189779",
       "numActivePhysicalBytes": "421140",
       "numBytes": "189779",
       "numCurrentPhysicalBytes": "70944",
       "numLongTermBytes": "0",
       "numLongTermLogicalBytes": "0",
     --
       "numRows": "263",
       "numTimeTravelPhysicalBytes": "350196",
       "numTotalLogicalBytes": "189779",
       "numTotalPhysicalBytes": "421140",
     --
                 "name": "location",
                 "type": "STRING"
               },
               {
     --
             "name": "location",
             "type": "RECORD"
           },
           {
     --
       "timePartitioning": {
         "type": "DAY"
       },
       "type": "TABLE"
     ```
     What it shows: Location asia-south1, DAY partitioning, now 263 rows / 189,779 bytes (210 rows on 29 Oct; the export keeps adding rows).
9. **Billing queries with bq (2b exploration and step A).**
   History (29 Oct, trial profile): `bq query … --dry_run "$(cat ~/explore_billing.sql)"`, then the same with `--maximum_bytes_billed=100000000 --max_rows=500 --format=csv … | cat > ~/trial_billing_rows.csv`; the same pair for `~/explore_tasks.sql`; then the portal's exact `BILLING_QUERY` with its three parameters: `bq query --project_id=<TRIAL_PROJECT_ID> --location=asia-south1 --use_legacy_sql=false <parameters> --dry_run "$(cat ~/billing_query.sql)"` and the same with `--maximum_bytes_billed=100000000 --format=csv … | cat`.
   Meant to prove: the query, parameters, partition filter and byte cap work on a real export (4 rows for one run).
   Ran successfully on 29 Oct; evidence: `~/trial_billing_rows.csv` on the laptop and the step A result in the build plan (4 rows matching the CSV, 29,668 bytes read, ₹0). The real queries were not re-run (BigQuery bills them, even if only inside the free tier). Read-only re-run (dry run = free, nothing is read):
   - R16 `bq query --project_id=$TP --location=asia-south1 --use_legacy_sql=false --parameter=run_id::<RUN_ID> --parameter=from_date::2026-10-26 --parameter=to_date::2026-11-01 --dry_run "$(cat ~/billing_query.sql)"`
     Output (30 Oct 2026, about 13:55 IST):
     ```
     Query successfully validated. Assuming the tables are not modified, running this query will process 34955 bytes of data.
     ```
     What it shows: The portal's exact query is valid with its three parameters and would read only 34,955 bytes (about 35 KB) thanks to the `_PARTITIONTIME` window, far under the 100 MB cap (step A read 29,668 bytes on 29 Oct; the table has grown since).
10. **Portal against the real trial export (2b piece 6).**
    History (29 Oct): `gcloud config configurations activate trial`, `gcloud auth application-default login`, `gcloud auth application-default set-quota-project <TRIAL_PROJECT_ID>` (23:04–23:05), the portal's routes on the trial config, then back: `gcloud config configurations activate company`, `gcloud auth login <COMPANY_ACCOUNT> --update-adc --force` (23:12).
    Meant to prove: `query_billing_rows` works end to end with real ADC.
    Ran successfully on 29 Oct (about 23:05–23:13); evidence: the result recorded in the build plan (`actual_error` None, actual ₹3.53016 = $0.0367768, estimate $0.0606469, +64.91%; trends ₹17.542377 for 5 runs). Not re-run (needs the config and ADC switch and runs a real BigQuery query).
11. **Nothing left running (cost check).**
    History: `gcloud ai endpoints list --region=asia-south1` (27 Oct 17:52, 28 Oct 02:03, 29 Oct 23:31) and `gcloud ai custom-jobs list --region=asia-south1 --filter="state=JOB_STATE_RUNNING"` (27 Oct).
    Meant to prove: no endpoint or job is billing by the hour.
    Ran successfully each time with 0 items (from build plan). Read-only re-run:
    - R17 `gcloud ai endpoints list --region=asia-south1` and `gcloud ai custom-jobs list --region=asia-south1 --filter="state=JOB_STATE_RUNNING"`
      Output (30 Oct 2026, about 13:55 IST):
      ```
      Using endpoint [https://asia-south1-aiplatform.googleapis.com/]
      Listed 0 items.
      Using endpoint [https://asia-south1-aiplatform.googleapis.com/]
      Listed 0 items.
      ```
      What it shows: 0 endpoints and 0 running custom jobs: nothing is billing by the hour.
12. **Sample pipeline with SDK logging, failed run with DEBUG logs (Part 3a).**
    Command (31 Oct, repo at `421e3a6`): `.venv/bin/python pipelines/sample_pipeline.py --fail --debug`
    Meant to prove: the embedded SDK imports and runs inside real Vertex AI steps, `log_level`
    DEBUG reaches the steps, and the failing step logs an ERROR with a stack trace and still
    ends FAILED.
    Ran successfully on 31 Oct 2026; job `sample-training-pipeline-20261031125538`, about $0.04.
    Evidence: the run in the Pipeline Dashboard (FAILED; parameters `log_level` DEBUG,
    `fail_on_purpose` true) and the five log lines in item 13. While it was running, the
    details dialog listed the not-yet-started steps as PENDING with "-" (see 3a). Not re-run
    (paid run). The `project_id` change (`747bb0a`) came after this run and has not been seen
    on a real run yet.
13. **SDK log lines in Cloud Logging (Part 3a).**
    Commands (31 Oct, laptop terminal and Cloud Shell, same output in both; `<JOB_ID>` = the job above):
    - `gcloud logging read 'jsonPayload.pipeline.pipeline_job_id="<JOB_ID>"' --project=<PROJECT_ID> --freshness=1d --limit=20 --format='table(timestamp, severity, jsonPayload.component.task_name, jsonPayload.message)'` (summary table; newest first, so the ERROR line is at the top: gcloud's default order)
    - `gcloud logging read 'jsonPayload.pipeline.pipeline_job_id="<JOB_ID>" AND severity=ERROR' --project=<PROJECT_ID> --freshness=1d --limit=1 --format=json` (the full ERROR entry)
    Meant to prove: SDK lines arrive as structured `jsonPayload` with the right entry level and
    every PRD field filled from the right source.
    Ran successfully on 31 Oct 2026. Evidence (from the two outputs):
    - 5 SDK lines: load-data DEBUG "Dataset columns", INFO "Loaded iris dataset"; train-model
      INFO "Training started", WARNING "fail_on_purpose is set, so this step will fail on
      purpose", ERROR "Training failed" with `stack_trace` ending "ValueError: Deliberate
      failure (fail_on_purpose=True) for the dashboard demo".
    - Entry level = our `severity`, and `severity` is removed from `jsonPayload`;
      `execution.log_level` stays. Vertex adds its own `jsonPayload.levelname` ("INFO" for
      every stdout line, "ERROR" for stderr), which is not the entry's level.
    - `pipeline_run_id` `<RUN_ID>` = the run's billing ID (Run ID in the dashboard);
      `task_id` `<TASK_ID>`; region asia-south1; `component_id` comp-train-model;
      service account `mlops-pipeline-sa@<PROJECT_ID>.iam.gserviceaccount.com`; hostname
      `cmle-training-workerpool0-…`; `duration_seconds` 3.895 on the ERROR line.
    - `machine_type` null (the metadata server returns nothing inside a Vertex step);
      `project_id` = `<PROJECT_NUMBER>` (from `CLOUD_ML_PROJECT_ID`), fixed in `747bb0a`.
    Read-only, so it could be re-run for free; not re-run for these notes.
14. **All Cloud Logging entries of one run, read with gcloud (Part 3b).**
    Commands (1 Nov, laptop terminal, company profile; `<JOB_ID>` = `sample-training-pipeline-20261031125538`):
    - Build the run's filter from the portal's details route (repo root, uvicorn on :8000 in
      real mode):
      ```bash
      curl -s http://localhost:8000/api/pipelines/<JOB_ID> | .venv/bin/python -c '
      import json, sys
      d = json.load(sys.stdin)
      ids = [t["custom_job_id"] for t in d["tasks"] if t["custom_job_id"]]
      jobs = " OR ".join("resource.labels.job_id=\"%s\"" % i for i in ids)
      run = "(resource.type=\"aiplatform.googleapis.com/PipelineJob\" AND resource.labels.pipeline_job_id=\"%s\")" % d["job_id"]
      print("timestamp>=\"%s\" AND (%s OR (resource.type=\"ml_job\" AND (%s)))" % (d["create_time"], run, jobs))
      ' > ~/logs_filter_125538.txt
      ```
      Output: one line starting `timestamp>="2026-10-31T07:25:41.931419Z"` with 2 custom job IDs
      (save-model never ran, so it has none): the same filter `logs.py` builds
      (`api_log_filter(run_log_filter(...), create_time)`).
    - `gcloud logging read "$(cat ~/logs_filter_125538.txt)" --project=<PROJECT_ID> --limit=500 --format=json | cat > pipelines/real_logs_125538.json`
      The first try with `> pipelines/real_logs_125538.json` crashed (snap `gcloud`: `OSError`
      Bad file descriptor, empty file); `| cat >` worked, like `bq` in 2b.
      `pipelines/real_logs_125538.json` is git-ignored and holds real IDs, never staged.
    Meant to prove: the portal shows every entry of the run (same count), and gives the real
    entry shapes for `logs.py`, its tests and the mock entries.
    Ran successfully on 1 Nov 2026: 169 entries, the same count as `GET /api/logs/<JOB_ID>`.
    Evidence: the counts and findings in Part 3b ("What the real data showed"): 5 SDK lines, 11
    run-level entries (8 without `message`), the traceback as 15 stderr ERROR lines, 163
    distinct `insertId`s, teardown lines about 3 minutes after the run's end. Read-only and
    free; not re-run for these notes.
15. **The Log Viewer's "Open in Cloud Logging" link (Part 3b).**
    Action (1 Nov, about 13:18 IST, browser): in the portal's Log Viewer, run `<JOB_ID>`, click
    "Open in Cloud Logging".
    Meant to prove: the link opens Logs Explorer with the viewer's own filter and a time range
    that includes every entry, so the portal and the Console show the same logs.
    Ran successfully on 1 Nov 2026: Logs Explorer showed the same query, 169 results, Info 138 /
    Error 29 / Debug 1 / Warning 1, last line "Job failed." at 13:11:28.571 (Logs Explorer local time): the same as
    the portal (6.2) and `gcloud` (item 14).

16. **Prebuilt container, empty registry and the sample model file (Part 4a, piece 0).**
    Commands (1 Nov, laptop terminal, company profile):
    - `gcloud artifacts docker images list asia-docker.pkg.dev/vertex-ai/prediction`
    - `gcloud ai models list --region=asia-south1 | cat`
      Output (1 Nov 2026):
      ```
      Using endpoint [https://asia-south1-aiplatform.googleapis.com/]
      Listed 0 items.
      ```
    - `gcloud storage cp gs://<BUCKET>/models/sample-model/model.pkl ~/sample-model.pkl`
    Meant to prove: the serving image the portal picks exists in the asia registry, the
    registry starts empty, and there is a real model file to upload.
    Ran successfully on 1 Nov 2026: `sklearn-cpu.1-5` listed (scikit-learn 0.20–1.6 and
    xgboost 0.82–2.1 images, the lists in `SERVING_IMAGES`); 0 models; `~/sample-model.pkl`
    999 bytes (0c's `save_model` output). Read-only apart from the local copy; free.
17. **Real v1 registration of the sample model (Part 4a, piece 5).**
    Action: in the portal (real mode), Model Registry → `iris-classifier`, Scikit-Learn 1.5.2,
    Python 3.11, Dev, label `team=dataops`, tag `baseline`, Version `v1`, file
    `~/sample-model.pkl` → "Register model". Then:
    - `gcloud ai models describe iris-classifier --region=asia-south1 --format="yaml(displayName,versionId,versionAliases,labels,artifactUri,containerSpec.imageUri,versionDescription)"`
    - `gcloud storage ls -l -r gs://<BUCKET>/registered-models/`
    - `gcloud storage cat gs://<BUCKET>/registered-models/iris-classifier/v1/metadata.json`
    Meant to prove: the five workflow steps really ran and every metadata field landed where
    D4 says.
    Ran successfully on 1 Nov 2026: portal 5 × DONE, Vertex version 1, File Check "pickle, 999
    bytes, modules: numpy, sklearn", scan complete. `describe`: `artifactUri`
    `…/iris-classifier/v1/artifacts`, `imageUri` `…sklearn-cpu.1-5:latest`, labels
    `baseline: ''`, `environment: dev`, `framework: scikit-learn`, `managed-by: mlops-portal`,
    `team: dataops`, `versionAliases` `v1` + `default`, `versionDescription` "Owner:
    <OWNER_EMAIL> | Framework: Scikit-Learn 1.5.2 | Python 3.11 | Environment: Dev",
    `versionId` '1'. `ls`: `model.pkl` 999 bytes + `metadata.json` 952 bytes. `cat`: all 12 PRD
    fields, `vertex_model` `projects/<PROJECT_NUMBER>/locations/asia-south1/models/iris-classifier`,
    `vertex_version_id` "1". Free (Model Registry has no charge; two tiny files in GCS).
18. **The same version again (Part 4a, piece 5).**
    Action: submit the v1 form again in the portal, then `gcloud storage ls -l -r gs://<BUCKET>/registered-models/`.
    Meant to prove: a registered version can't be overwritten (D5).
    Ran successfully on 1 Nov 2026: 409 "Upload to Cloud Storage: version v1 of iris-classifier
    already exists (registered versions can't be overwritten)" (Google's precondition);
    nothing changed in GCS.
19. **A second version (Part 4a, piece 5).**
    Action: the same form with Version `v2` → "Register model". Then:
    - `gcloud ai models list-version iris-classifier --region=asia-south1`
    - `gcloud ai models describe iris-classifier@1 --region=asia-south1 --format="value(versionAliases)"`
    - `gcloud storage ls -l -r gs://<BUCKET>/registered-models/`
    Meant to prove: the same Model Name becomes a new Vertex version, made the default (D4).
    Ran successfully on 1 Nov 2026: portal "Vertex version 2", table "v2, default (#2)";
    `list-version` → `iris-classifier@1` and `@2`; `@1`'s aliases → `v1` (the default moved to
    v2); GCS has `v1/` and `v2/`, each with `artifacts/model.pkl` + `metadata.json`.
20. **The build service account and its three rights (Part 4b, piece 0).**
    Commands (2 Nov, laptop terminal, company profile): `gcloud iam service-accounts create
    mlops-build-sa`; `storage.objectViewer` on `gs://<BUCKET>` and `artifactregistry.writer` on
    `mlops-repo` with `add-iam-policy-binding` (the same bindings as `setup.sh` section 6, run by
    Rohit); `logging.logWriter` on the project, granted by the owner. Check:
    - `gcloud projects get-iam-policy <PROJECT_ID> --flatten="bindings[].members" --filter="bindings.members:mlops-build-sa"`
    Meant to prove: the build runs with only the three rights of D2.
    Ran successfully on 2 Nov 2026: the two binding commands printed the new bindings; the
    project-level check lists `roles/logging.logWriter` for `mlops-build-sa`. The log role was
    first added to Rohit's own account by mistake, then fixed by the owner. Free.
21. **Local Docker build and run of the sample image (Part 4b, piece 0).**
    Action: build context made with `custom_image.build_context` from the sample
    `predictor.py` / `requirements.txt`, then `docker build` and `docker run` with
    `LOCAL_ARTIFACTS_DIR` pointing at the folder holding `model.txt`; `GET /health` and a
    `POST /predict` with three iris rows. The Docker daemon had to be started first
    (`sudo systemctl start docker`).
    Meant to prove: the Dockerfile, `server.py` and the sample predictor work before paying for a
    cloud build.
    Ran successfully on 2 Nov 2026: build 57 s; `{"status": "ok"}`; `{"predictions": [0, 1, 2]}`;
    image 567 MB unpacked. Free (local only).
22. **Unpinned requirements are refused (Part 4b, real check 1).**
    Action: in the portal (real mode), Method 2 with `backend/requirements.txt` as the
    requirements file.
    Meant to prove: validation runs before any cloud call (D3).
    Ran successfully on 2 Nov 2026: 400 "Validate files: requirements.txt line 5: write it as
    package==version, e.g. numpy==1.26.4". Nothing uploaded or built. Free.
23. **First v1 tries: the Cloud Build 404 (Part 4b, real check 2 before `7807fd4`).**
    Action: in the portal, `lgbm-iris` v1 with no container image. Then `gcloud builds list
    --region=<REGION>` and `gcloud builds describe <BUILD_ID> --region=<REGION>`.
    Meant to prove: the build path works end to end.
    What happened on 2 Nov 2026: the portal showed "Build container image failed: 404 Requested
    entity was not found" although `gcloud builds describe` showed status SUCCESS (62 s). Over the
    tries, 5 builds: 3 SUCCESS (images pushed) and 2 FAILURE with `FETCH_SOURCE_FAILED` after 19 s,
    because the portal took the 404 as a failure and its clean-up deleted `build-context.tar.gz`
    while Cloud Build was still starting. Fixed in `7807fd4` (D8). Cost: a few build-minutes,
    inside the free tier.
24. **v1 with a Cloud Build image (Part 4b, real check 2 after `7807fd4`).**
    Action: in the portal, `lgbm-iris` v1: LightGBM 4.6.0, Python 3.11, QA, label
    `team=dataops`, tag `custom`, the three sample files, no container image → "Register model".
    Then `gcloud ai models describe lgbm-iris --region=<REGION>` and `gcloud storage ls -r
    gs://<BUCKET>/registered-models/lgbm-iris/`.
    Meant to prove: all six steps really ran and Vertex AI has a custom container model.
    Ran successfully on 2 Nov 2026: portal 6 × DONE, build SUCCESS in 64 s (`<BUILD_ID>`), Vertex
    version 1. `describe`: `containerSpec` `imageUri`
    `<REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/lgbm-iris:v1`, `healthRoute` `/health`,
    `predictRoute` `/predict`, `containerPort` 8080; labels `custom: ''`, `environment: qa`,
    `framework: lightgbm`, `managed-by: mlops-portal`, `team: dataops`; `versionAliases` `v1` +
    `default`; `versionId` '1'. `ls`: `v1/artifacts/model.txt`, `v1/source/build-context.tar.gz`,
    `v1/source/predictor.py`, `v1/source/requirements.txt`, `v1/metadata.json`. About $0.006
    (one ~1-minute build, inside the free tier).
25. **v2 with Rohit's own image (Part 4b, real check 3).**
    Action: the same form with Version `v2` and the container image
    `<REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/lgbm-iris:v1`. Then `gcloud ai models
    list-version lgbm-iris --region=<REGION>` and `gcloud storage ls -r
    gs://<BUCKET>/registered-models/lgbm-iris/v2/`.
    Meant to prove: an own image skips the build and becomes a new Vertex version.
    Ran successfully on 3 Nov 2026: step 4 "SKIPPED (own image)", Image Source "Provided by
    user", Vertex version 2; `list-version` → `lgbm-iris@1` and `@2`; `v2/` has
    `artifacts/model.txt`, `source/predictor.py`, `source/requirements.txt` and `metadata.json`,
    and no `build-context.tar.gz`. Free.
26. **v1 again (Part 4b, real check 4).**
    Action: submit the v1 form again, then `gcloud builds list --region=<REGION>`.
    Meant to prove: a registered version can't be reused, and nothing is built for it.
    Ran successfully on 3 Nov 2026: 409 "Upload to Cloud Storage: version v1 of lgbm-iris already
    exists (registered versions can't be overwritten)" at once; the newest build in the list is
    unchanged. Free.
27. **Clean-up of the untagged images (Part 4b).**
    Action: Rohit deleted the untagged images that the pre-fix builds of item 23 had pushed.
    Result: `mlops-repo` keeps `lgbm-iris:v1`, which both registered versions use, for Part 5.
28. **Serving quota in asia-south1 (Part 5, piece 0).**
    Command (3 Nov, laptop terminal, company profile): `gcloud alpha services quota list
    --service=aiplatform.googleapis.com --consumer=projects/<PROJECT_ID>
    --filter="metric~custom_model_serving" --format=json | python3 -c '...'` (a short Python
    filter of the JSON; its body was not saved).
    Meant to prove: a deployment can't fail on quota.
    Ran successfully on 3 Nov 2026: `custom_model_serving_cpus` asia-south1 **4500**;
    `nvidia_t4_gpus` asia-south1 **14**; per-family lines (c2, n2, n2d 450, c2d 21, l4 28) (D10).
    Free.
29. **The Vertex AI service agent's role (Part 5, piece 0).**
    Command (3 Nov, Rohit): `gcloud projects get-iam-policy <PROJECT_ID> --flatten=bindings
    --filter="bindings.members:gcp-sa-aiplatform.iam" --format="table(bindings.role,
    bindings.members)"`.
    Meant to prove: Vertex itself can write request-response logs to BigQuery (D7).
    Ran successfully on 3 Nov 2026: `roles/aiplatform.serviceAgent` for
    `service-<PROJECT_NUMBER>@gcp-sa-aiplatform.iam.gserviceaccount.com`. Free.
30. **No endpoints before Part 5 (Part 5, piece 0).**
    Command (3 Nov, Rohit): `gcloud ai endpoints list --region=asia-south1` (as in item 11).
    Meant to prove: nothing is billing by the hour, and the dashboard's empty state is real.
    Ran successfully on 3 Nov 2026: "Listed 0 items."; the portal agrees (real `GET
    /api/deployments` → `"deployments": []`, 6.2). Free.
31. **The BigQuery dataset for request-response logging (Part 5, piece 0).**
    Commands (3 Nov, Rohit): `bq ls <PROJECT_ID>:endpoint_logs | cat` and `bq show` on
    `<PROJECT_ID>:endpoint_logs`.
    Meant to prove: the dataset in `endpoint_logs_dataset` exists (Vertex creates only the table).
    Ran successfully on 3 Nov 2026: `bq ls` printed nothing (the dataset exists, no tables yet);
    `bq show`: created 28 Oct by the project owner, ACL owners / projectWriters / projectReaders.
    Free (metadata only).
32. **Real deploy of `lgbm-iris` v1 to `iris-endpoint` (Part 5, piece 7).**
    Action (3 Nov, portal in real mode, `use_mock_data: false`): Model Deployment → `lgbm-iris`,
    version 1, `iris-endpoint` (new), e2-standard-2, Min / Max 1, autoscaling off, no accelerator,
    traffic 100, `mlops-pipeline-sa`, request-response logging ticked → Deploy; then, with
    `ENDPOINT_ID=<ENDPOINT_ID>`: `gcloud ai endpoints describe $ENDPOINT_ID --region=asia-south1
    --format="yaml(displayName,deployedModels,trafficSplit,predictRequestResponseLoggingConfig)" | cat`.
    Meant to prove: the whole deploy path, the dashboard row and costs ($0.0926 / $2.2214 /
    $67.5676), the machine, service account and logging settings on Vertex, and whether
    `mlops-pipeline-sa` can read the model files (D6).
    Ran successfully on 3 Nov 2026: clicked about 17:02 IST, endpoint created 17:02:30, blue box
    "Deploying lgbm-iris version 1 to iris-endpoint (new endpoint) … Traffic split: this model:
    100% … Request-response logging: On". `GET /api/deployments` showed 0 endpoints for about 1–2
    min, then `iris-endpoint` with NO MODEL DEPLOYED for the whole deploy. Green about 20 min after
    the click: "Deployed lgbm-iris version 1 to iris-endpoint. It is billed every hour until it is
    undeployed."; the deployed model's `createTime` 17:06:02. Dashboard: `iris-endpoint`,
    `<ENDPOINT_ID>`, `lgbm-iris`, 1, DEPLOYED, e2-standard-2, "1 (min 1, max 1)", asia-south1;
    cost $0.0926 / $2.2214 / $67.5676, accelerator $0.0000 (= P1). `describe`: `machineType`
    e2-standard-2, min / max 1, `displayName` `lgbm-iris-v1`, `model`
    `projects/<PROJECT_NUMBER>/…/models/lgbm-iris`, `modelVersionId` '1', `serviceAccount`
    `mlops-pipeline-sa@…`, `status.availableReplicaCount` 1, `trafficSplit`
    `{<LGBM_DEPLOYED_MODEL_ID>: 100}`, `predictRequestResponseLoggingConfig` `enabled: true`,
    `samplingRate: 1.0`, `outputUri` `bq://<PROJECT_ID>.endpoint_logs.request_response_logging`
    (Vertex added the table name to our dataset-only URI).
33. **A real prediction (Part 5, piece 7).**
    Command: `gcloud ai endpoints predict $ENDPOINT_ID --region=asia-south1
    --json-request=$HOME/iris_request.json --format=json | cat`, with `iris_request.json` =
    `{"instances": [[5.1,3.5,1.4,0.2],[5.9,3.0,4.2,1.5],[6.7,3.0,5.2,2.3]]}`.
    Meant to prove: the Method 2 image serves on Vertex (expected predictions `[0, 1, 2]` and a
    `deployedModelId`).
    Ran successfully on 3 Nov 2026: `predictions` `[0, 1, 2]`, `deployedModelId`
    `<LGBM_DEPLOYED_MODEL_ID>`, `modelDisplayName` "LightGBM iris", `modelVersionId` "1". The first
    real proof of the 4b Method 2 image on Vertex; D6 answered: `mlops-pipeline-sa` can read the
    `AIP_STORAGE_URI` copy.
34. **Request-response logging rows (Part 5, piece 7).**
    Commands: `bq ls <PROJECT_ID>:endpoint_logs` and a `SELECT COUNT(*)` on
    `endpoint_logs.request_response_logging` with `bq query`, about 5–18 min after item 33.
    Meant to prove: Vertex creates the table and its service agent writes the logged requests (D7).
    Ran successfully on 3 Nov 2026: `request_response_logging`, TABLE, time partitioning HOUR on
    `logging_time` (created by Vertex); `COUNT(*)` → 1 row. D7 answered: the service agent's
    project role (`roles/aiplatform.serviceAgent`) is enough, no dataset binding needed; a custom
    container is logged too.
35. **A second model at 50% (Part 5, piece 7).**
    Action: deploy `iris-classifier` v2 into the same `iris-endpoint` at 50%; describe again;
    predict 14 times (4, then 10).
    Meant to prove: the traffic split live (two deployed model IDs answering, a 50 / 50
    `trafficSplit`), the prebuilt sklearn container, and the endpoint cost $0.1851/h.
    Ran successfully on 3 Nov 2026: blue box "(existing endpoint) … Traffic split:
    <LGBM_DEPLOYED_MODEL_ID>: 50%, this model: 50% … Request-response logging: On" (the endpoint's
    own setting); green after about 13 min (`createTime` 17:32:32). Dashboard: two rows
    (`lgbm-iris` 1, `iris-classifier` 2), both DEPLOYED; endpoint cost $0.1851 / $4.4428 /
    $135.1353, replica count 2 (= P2). `describe`: `displayName`s `lgbm-iris-v1` and
    `iris-classifier-v2`, `trafficSplit` 50 / 50. 14 predictions: 11 answered by `lgbm-iris` and 3
    by `iris-classifier`, every one `[0, 1, 2]`. `--format="value(...)"` prints `[0, 1, 2]` as
    ";1;2" (the 0 shows as blank); cosmetic.
36. **Logs if the deploy fails or takes over ~25 minutes (Part 5, piece 7, only if needed).**
    Command: `gcloud logging read` on the endpoint's resource (`aiplatform.googleapis.com/Endpoint`,
    the endpoint ID), last hour.
    Meant to prove: why a deploy failed (for example a 403 on the model files for a custom service
    account, D6).
    Not needed on 3 Nov 2026: both deploys succeeded (about 20 and 13 minutes).
37. **Clean-up (Part 5, piece 7).**
    Commands that failed first: `gcloud ai endpoints undeploy-model` of `lgbm-iris` while it still
    had traffic and `iris-classifier` stayed → FAILED_PRECONDITION "The endpoint's traffic split
    includes ID of the DeployedModel to be undeployed … Please update your traffic_split mapping";
    `gcloud ai endpoints delete` with models deployed → "has deployed or being-deployed
    DeployedModel(s). Please undeploy all DeployedModel(s) before deleting the Endpoint".
    Working order: `gcloud ai endpoints undeploy-model $ENDPOINT_ID --region=asia-south1
    --deployed-model-id=<IRIS_DEPLOYED_MODEL_ID> --traffic-split=<LGBM_DEPLOYED_MODEL_ID>=100`, then
    `gcloud ai endpoints undeploy-model $ENDPOINT_ID --region=asia-south1
    --deployed-model-id=<LGBM_DEPLOYED_MODEL_ID>` (last model, no split needed), then `gcloud ai
    endpoints delete $ENDPOINT_ID --region=asia-south1 --quiet`, then `gcloud ai endpoints list
    --region=asia-south1`.
    Meant to prove: nothing is left billing (must print "Listed 0 items.").
    Ran successfully on 3 Nov 2026: "Listed 0 items.". Lesson for Part 6: undeploy must send the
    new split for the remaining models, and delete must refuse an endpoint with models. Cost of
    items 32–37: one e2-standard-2 node for about 48 min plus one for about 18 min → about $0.10
    (about ₹9).

38. **Monitoring access check (Part 6, before the real check).**
    The `cloudresourcemanager` `testIamPermissions` route is not enabled in the company project, so
    access to Cloud Monitoring was checked with a direct `timeSeries` read of the
    `prediction_count` metric instead.
    Meant to prove: the ADC account can read Cloud Monitoring (what `prediction_series` needs).
    Ran successfully on 3 Nov 2026: the read answered `{"unit": "1"}` (no error).
39. **Two models and active predictions (Part 6, real check, portal in real mode).**
    Deploy `lgbm-iris` v1 to a new `iris-endpoint` (Model Deployment), 5 predictions (each
    `[0, 1, 2]`, 3 iris rows per request), then `iris-classifier` v2 into it at 50% (the form showed
    "<LGBM_DEPLOYED_MODEL_ID>: 50%, this model: 50%"); then Endpoint Management → Details.
    Meant to prove: the details dialog, the cost and the active predictions on a real endpoint.
    Ran successfully on 3 Nov 2026 (about 22:00 IST onward): dashboard $0.1851 / $4.4428 /
    $135.1353; active predictions `lgbm-iris` **15**, `iris-classifier` 0 (15 = 5 requests × 3
    instances: the metric counts instances); Delete endpoint disabled with "Undeploy all models
    first".
40. **Undeploy both models from the portal (Part 6, real check).**
    Undeploy `lgbm-iris` (50%), then the last model `iris-classifier`, each by typing
    `iris-endpoint` in the confirmation.
    Meant to prove: the portal sends the right split (the `gcloud` try in Part 5 item 37 failed
    without one) and the last model needs none.
    Ran successfully on 3 Nov 2026: first dialog "Traffic after undeploy:
    <IRIS_DEPLOYED_MODEL_ID>: 100%", Vertex accepted it (no FAILED_PRECONDITION), green "Undeployed
    lgbm-iris v1 from iris-endpoint", cost $0.1851 → $0.0926/h, list "iris-classifier v2 (100%)";
    second dialog "none (this is the last model)", green, status NO MODEL DEPLOYED, $0.0000.
41. **Delete the endpoint from the portal, then check with gcloud (Part 6, real check).**
    Portal: Delete endpoint on `iris-endpoint`; then `gcloud ai endpoints list --region=asia-south1`.
    Meant to prove: nothing is left billing.
    Ran successfully on 3 Nov 2026 (by about 23:20 IST): "Deleted endpoint iris-endpoint."; gcloud
    "Listed 0 items.". Cost of items 39–41: **about $0.12**.

42. **Build the image and run it in mock mode (Part 7).**
    `docker build -t mlops-portal .`, then
    `docker run --rm -p 8080:8080 -v "$PWD/config.mock.yaml:/app/config.yaml:ro" mlops-portal`;
    `curl` on :8080.
    Meant to prove: the Dockerfile builds, and the container serves app + API with no credentials.
    Ran by Rohit, 4 Nov ~13:20:
    ```
    docker build: 65.3 s, 20/20 steps
    /api/health   → project_id your-project-id, use_mock_data true
    /api/pipelines → mock run demo-training-pipeline
    GET /         → 200
    ```
43. **Run the image in real mode (Part 7).**
    `docker run --rm -p 8080:8080 -v "$PWD/config.yaml:/app/config.yaml:ro"
    -v "$HOME/.config/gcloud/application_default_credentials.json:/adc.json:ro"
    -e GOOGLE_APPLICATION_CREDENTIALS=/adc.json mlops-portal`; `curl` on :8080; `docker images`.
    Meant to prove: config and ADC mounted read-only are enough for real Google calls (UID 1000 can
    read the 600-permission ADC file).
    Ran by Rohit, 4 Nov ~13:20:
    ```
    /api/health    → <PROJECT_ID>, use_mock_data false
    /api/pipelines → real run <RUN_ID> FAILED, 776 s
    image: 567 MB on disk, 105 MB content
    ```
44. **Local CI run (Part 7; Claude Code ran it, read-only).**
    In a new scratchpad folder: `git -C <repo> archive HEAD | tar -x` (commit `88c0e7a`), mock
    `config.yaml` with the CI's `sed` line, then the CI commands one by one with no ADC
    (`env -u GOOGLE_APPLICATION_CREDENTIALS CLOUDSDK_CONFIG=<empty folder>`).
    Meant to prove: `.gitlab-ci.yml`'s commands pass on a clean copy without credentials (run before
    the shared runners were switched on; item 45).
    Ran on 4 Nov 2026:
    ```
    grep '^use_mock_data' config.yaml → use_mock_data: true
    pytest backend sdk -q             → 197 passed, 14 warnings in 4.73s
    npm ci --prefix frontend          → found 0 vulnerabilities
    npm --prefix frontend run lint    → oxlint, exit 0
    npm --prefix frontend run build   → ✓ built in 701ms (chunk-size warning only)
    ```
45. **CI on the company's shared GitLab runners (Part 7).**
    GitLab → Settings → CI/CD → Runners: instance runners switched on for the project; then the
    pipeline for `c0ac495`.
    Meant to prove: `.gitlab-ci.yml` runs in GitLab with no credentials.
    Ran by Rohit, 4 Nov ~14:25:
    ```
    runners: 2 shared runners online (vm-gitlab-runner, docker-build), Docker executors, owned by the GitLab admin; no tags needed
    pipeline #6534: created before the runners were on, stayed pending, cancelled
    pipeline #6535 on c0ac495: passed
      frontend       lint + build: passed
      backend-tests  python:3.11-slim, no credentials, "197 passed, 1 warning in 4.86s", on vm-gitlab-runner, 1 min 17 s
    ```

46. **CI after Part 1e.**
    The pipeline GitLab started for `3e9dad0` (`1e: dev notes`) after the push.
    Meant to prove: the 10 new 1e tests also pass in GitLab with no credentials.
    Ran by Rohit, 4 Nov ~18:00 (read from the GitLab job pages):
    ```
    pipeline #6539 on 3e9dad06: passed (1 min 6 s)
      frontend       job #18350: npm ci 0 vulnerabilities, lint 0 warnings / 0 errors, build OK (911.21 kB, the known chunk-size warning), 35 s
      backend-tests  job #18351: python:3.11-slim, no credentials, "210 passed, 1 warning in 4.15s", on vm-gitlab-runner, 1 min 5 s
    ```
    The 1 warning is Starlette's `httpx` notice. Both jobs print a "no matching files" cache warning
    (`.cache/pip`, `frontend/node_modules/`): the cache paths save nothing, so each run downloads its
    packages again (~1 min); harmless, left as is.

47. **CI after Part 2c.**
    The pipeline GitLab started for `7735d26` (`2c: test IDs and dev notes inventory`) after the
    push of the three 2c commits (`8c04f92`, `cad776e`, `7735d26`).
    Meant to prove: the 2c tests (C12–C14, updated P7 / P8 / P10 (pipelines)) also pass in GitLab
    with no credentials.
    Ran by Rohit, 4 Nov (read from the GitLab pipeline page):
    ```
    pipeline #6545 on 7735d26: passed
      frontend       lint 0 warnings / 0 errors, build OK
      backend-tests  213 passed
    ```

48. **Real-mode checks on 6 Nov (cost estimate and billing export).**
    Ran by Rohit, 6 Nov, in his own terminal (read-only calls only):
    - `curl -s localhost:8000/api/health` → `use_mock_data` false; `/api/pipelines` → 5 runs (mock: 3).
    - `curl -s localhost:8000/api/costs/sample-training-pipeline-20261031125538`: FAILED run,
      `billing_export_configured` false, estimated 0.0636985 (compute 0.0568059 incl. the 0.03 fee,
      storage 0.0068926). Claude re-did the maths by hand from `config.yaml` prices: load-data 539 s on
      e2-highmem-2 = 0.12484 × 539 / 3600 = 0.018691 compute and 0.0321 × 539 / 3600 = 0.004806 storage;
      train-model 234 s = 0.008115 compute; compute total 0.018691 + 0.008115 + 0.03 = 0.056806: all match.
    - `bq ls --project_id=<the config.yaml project> billing_export` → "Not found: Dataset"; `bq ls` of that
      project (company profile active) → only the dataset `endpoint_logs`. This agrees with 6.4 item 8
      (the company owner confirmed there is no billing export); the export lives in the trial project, so
      real-mode Cost Analysis on the company profile shows the estimate only.

49. **The two 8a cloud checks.** Ran by Rohit, 6 Nov (both passed).
    (a) Container: `docker build -t mlops-portal .` then
    `docker run --rm --entrypoint ls mlops-portal /app/serving` → expected `server.py`.
    (b) The new project filter, as a free BigQuery dry run on the trial export (trial profile active,
    `config.yaml`'s commented trial `billing_table` line is read by the command):
    ```bash
    T=$(sed -n 's/^# billing_table: *"\(.*\)".*$/\1/p' config.yaml); TP=${T%%.*}
    bq query --project_id="$TP" --dry_run --use_legacy_sql=false \
      --parameter=project_id:STRING:"$TP" --parameter=run_id:STRING: \
      --parameter=from_date:STRING:2026-10-01 --parameter=to_date:STRING:2026-11-01 \
      "$(.venv/bin/python -W ignore -c "import sys; sys.path.insert(0,'backend'); import billing; print(billing.BILLING_QUERY.format(table='$T'))" 2>/dev/null)"
    ```
    Meant to prove: (a) the image holds `serving/server.py`, so a Method 2 build can read it;
    (b) BigQuery accepts the SQL with the new `project_id` parameter.
    Output (6 Nov 2026; Docker daemon started with `sudo systemctl start docker`, commands run with `sudo`):
    ```
    $ sudo docker build -t mlops-portal .
    [+] Building 2.1s (21/21) FINISHED      (step "[stage-1 6/9] COPY serving/ serving/" present; layers CACHED)
    $ sudo docker run --rm --entrypoint ls mlops-portal /app/serving
    server.py
    $ bq query ... --dry_run ...             (trial profile, trial export, project_id = the table's project)
    Query successfully validated. Assuming the tables are not modified, running this query will process 52872 bytes of data.
    $ sudo docker run --rm --entrypoint python mlops-portal -W ignore -c "... build_context('def load(a): pass', 'numpy==1.26.4', '3.11') ... print(sorted(tarfile.open(...).getnames()))"
    ['Dockerfile', 'predictor.py', 'requirements.txt', 'server.py']
    ```
    The last command runs, inside the image and with no Google call, the exact step that used to need
    the missing file: the Cloud Build context is made with `server.py` in it.
    What this does not prove: a full Method 2 build inside the container (a real Cloud Build, a few cents)
    was not run, and a dry run reads no rows, so the filter's effect on real numbers is untested
    (the trial export holds one project).

50. **Part 9a: 30 new pipeline runs (6 names × 5, one `--fail` per name).** Done by Rohit, 12–13 Nov 2026 (company project).
    Names: `churn-prediction-pipeline`, `fraud-detection-pipeline`, `demand-forecast-pipeline`,
    `customer-segmentation-pipeline`, `price-optimization-pipeline`, `recommendation-pipeline` (these replace the names
    planned on 12 Nov). 8 batches of up to 4 commands run together, e.g.
    `.venv/bin/python pipelines/sample_pipeline.py --name demand-forecast-pipeline & … & wait`; each batch started after the
    previous batch's runs finished. Batch Job ID suffixes: `20261112213129`, `20261112220224`, `20261113003936`,
    `20261113010206`, `20261113103443`, `20261113110223`, `20261113115202`/`…115203`, `20261113120955`.
    `--fail` went to customer-segmentation (batch 1), churn-prediction (2), recommendation (3), demand-forecast (4),
    price-optimization and fraud-detection (5). Each batch's first Refresh: 4 new, 9 Vertex calls (batch 8: 2 new, 5 calls).
    Final Refresh: `{"new_runs":0,"updated_runs":0,"skipped_finished":35,"vertex_calls":1}`; dashboard "1–10 of 35".
    Per pipeline (`/api/cost-per-pipeline`, all `runs_without_estimate` 0):

    | Pipeline | Runs | Succeeded / Failed | Total estimated cost (USD) | Average per run |
    |---|---|---|---|---|
    | sample-training-pipeline | 5 | 3 / 2 | 0.3558 | 0.0712 |
    | recommendation-pipeline | 5 | 4 / 1 | 0.3442 | 0.0688 |
    | price-optimization-pipeline | 5 | 4 / 1 | 0.3358 | 0.0672 |
    | customer-segmentation-pipeline | 5 | 4 / 1 | 0.3193 | 0.0639 |
    | demand-forecast-pipeline | 5 | 4 / 1 | 0.3106 | 0.0621 |
    | fraud-detection-pipeline | 5 | 4 / 1 | 0.2800 | 0.0560 |
    | churn-prediction-pipeline | 5 | 4 / 1 | 0.2715 | 0.0543 |

    Proves: 7 pipelines × 5 runs, paging over 35 runs, the per-pipeline table with seven rows, and that Refresh fetches
    only new and unfinished runs. Cost: 30 sample runs, about $2 by the estimate (sum of the six new totals ≈ $1.86).

### 6.5 Test gaps
| No automated test yet | One-line answer if asked "why not?" |
|---|---|
| `pipelines.py` leftovers: the still-running branches of `duration_seconds` / `logging_url` (they use the current time), the run-level `logging_url` and `job_details_to_dict` on a full job (skipping the run's own "task", parameters) | Part 1e (`6bc951f`) unit-tests the rest of the Module 1 mapping (P1–P10 (pipelines)), and `task_dependencies` has G1–G2. These leftovers are checked by the real :8001 curl and the details dialog (6.2); a frozen clock or a `FakeJob` with `jobDetail.taskDetails` would be the next tests. |
| Execution graph frontend (`PipelineGraph.jsx`, `taskLevels`) | No frontend tests, like the other sections; checked on screen in mock mode (4 Nov). `taskLevels` is pure and would be a cheap first JS test (a branching pipeline in particular, which our 3-step sample doesn't have). |
| `GET /api/health` | Covered by curl in mock and real mode; it only passes settings through. `GET /api/pipelines` has a test since Part 9 (SY3: it reads the database). |
| 502 path of the details route when Vertex AI fails | Seen by hand (expired login, backend stopped). A wrong or malformed Job ID (404) has a test since 8a (P11 (pipelines)); Refresh's 502 has one since Part 9 (SY5). |
| `billing.query_billing_rows` and `BILLING_QUERY` | It needs a real BigQuery table; the exact SQL was run by hand on the trial export (6.4 items 9–10), and all maths around it is unit-tested. Since 8a the SQL text and the parameters (including `project_id`) are checked with a fake BigQuery client (B13); real BigQuery is still checked by hand, and the BigQuery dry run of the new `project.id` filter passed on 6 Nov (6.4 item 49; it reads no rows). |
| `logs.read_log_entries` (the real Cloud Logging call) | No automated test: it needs real Cloud Logging. Covered by the real curl checks (169 entries on the 31 Oct run, 119 on an older run; 6.2) and the `gcloud` count (6.4 item 14); every function around it is unit-tested (L1–L12) and the route runs in mock mode (A1–A7 (logs)), including its 502 path. |
| Log Viewer browser logic (`filterEntries`, `severityRank`, `uniqueTaskNames`) | Frontend, like the row below; the expected counts were checked once in node with the real functions on the real run's 169 entries, and again by hand in the browser. A small JS test runner would be the next step if the frontend gets tests. |
| `models.py` real Google calls: `upload_model_file`, `find_parent_model`, `register_in_vertex`, `write_metadata`, `real_registration` (409 / clean-up / 502 paths), `version_folder_used`, `model_to_dict` (now a pure function in `model_metadata.py`, still without a unit test) and the real `list_models` | Like 2b's BigQuery query, they need real Cloud Storage and Vertex AI; checked live (6.4 items 17–19: v1, the 409, v2, each confirmed with `gcloud`; 6.2 curl of the real list). Every rule around them is unit-tested (MF, MM) and the routes run in mock mode (MA1–MA8). Fakes for `storage` / `aiplatform` would be the next tests, mainly for the clean-up path. |
| Model Registry frontend (`ModelRegistry.jsx`, `ModelForm.jsx`, `RegistrationStatus.jsx`, `ModelTable.jsx`, `readJson` / `postForm`) | No frontend tests, like the row below; clicked through in mock mode (every message) and used for the real registrations. |
| `custom_models.py` real Google calls: `upload_step`, `upload_sources`, `delete_blobs`, `real_custom_registration` (409 / clean-up / 502 paths) | Same reason as the `models.py` row: they need real Cloud Storage, Cloud Build and Vertex AI. Checked live (6.4 items 22–26). The Cloud Build call itself has fake-client tests (CB1–CB3), every check is unit-tested (CF, CI) and the route runs in mock mode (CA1–CA9). A fake `storage` client for the clean-up path is the next test. |
| `serving/server.py` (the prediction server inside the image) | Runs only inside the container; checked by the local Docker run (6.4 item 21: `/health` ok, predictions [0, 1, 2]). `read_instances` is a pure function and the cheap next unit test. |
| A user's own container image | Checked by URI format only; Vertex pulls it at deploy time. Part 5's real deploy (3 Nov, 6.4 items 32–33) pulled `lgbm-iris:v1`, the image both registered versions use, and it served `[0, 1, 2]`; a wrong image would still show up only at deploy. |
| `vertex_deploy.py` real calls (`model_versions`, `endpoint_dicts`, `model_version_exists`, `endpoints_called`, `create_endpoint`, `start_deploy`, `operation_status`) and `deployments.py`'s real path (`existing_endpoint`, `real_deployment`, the 502 messages, the digits-only check of `deployment_status`) | They need real Vertex AI. The two list calls were checked live on :8001 (6.2); creating, deploying and polling were checked by the real deploy on 3 Nov (6.4 items 32 and 35: a new endpoint, an existing one at 50%, two operations polled until done). Every rule around them is unit-tested (P, T, V, R) and the four routes run in mock mode (A1–A10 (deploy)). A fake `EndpointServiceClient`, like CB1–CB3's fake Cloud Build client, is the next test (`build_deployed_model` is pure and the cheapest one to add). |
| Part 6 real calls: `endpoint_dict`, `prediction_series`, `start_undeploy`, `delete_endpoint` and `endpoints.py`'s real path (`load_endpoint`'s 404 / 502, `load_prediction_counts` turning any error into `None`, the 409 for Vertex's `FailedPrecondition`) | They need a real endpoint and Monitoring; checked live by Rohit on 3 Nov (6.4 items 38–41) and with unknown IDs on :8001 (6.2); every rule around them is unit-tested (U1–U9, P1 (predictions)) and the routes run in mock mode (E1–E13). The `FailedPrecondition` → 409 path was never triggered, because the portal always sends the split. Since 8a the swallowed Monitoring error is printed to stderr and tested (E14). |
| Endpoint Management frontend (`groupByEndpoint`, the polling effect, `ConfirmDialog`'s exact-name rule, `formatSplit`) | No frontend tests, like the other sections; clicked through in mock mode (Part 6 "Browser checks") and used for the real undeploys and delete (6.4 items 40–41). |
| Model Deployment frontend (`changedForm` rules, the polling effect, `splitText`, `DeploymentForm.jsx`, the two tables) | No frontend tests, like the other sections; clicked through in mock mode (Part 5 "Browser checks") and used for the two real deploys (6.4 items 32 and 35). `changedForm` and `splitText` are pure and would be the first JS tests. |
| Method 2 frontend (`CustomModelFiles.jsx`, the method switch, the new status rows) | No frontend tests, like the other sections; used for the real registrations (6.4 items 22–26). |
| `config.py` (missing `config.yaml` message) | Small and seen by hand; low risk. |
| All frontend files (`App.jsx`, sections, `api.js`, `format.js`, `csv.js`) | The PRD asks for unit tests for core backend functionality; the frontend is checked by lint, build and clicking through every screen. |
| `setup.sh` | Infrastructure script that creates cloud resources; verified by running it for real (6.4). |
| `pipelines/sample_pipeline.py` (no automated test of the pipeline file itself) | Running it costs money. Each 3a piece compiled it and checked `sample_pipeline.json` with a print-only script (components, embedded SDK, placeholders, parameters; 6.2), and the Cloud Logging side was checked by one real run (6.4 items 12–13). A pytest version of that JSON check is the cheap next test. |
| `project_id` passed from `config.yaml` (`747bb0a`) on a real run | Compiled and unit-tested (S16); the next paid run will show it in the logs. |
| `read_metadata_server` against a real metadata server | Faked in every SDK test; on the real run the service account came back and the machine type didn't (documented). |
| `write_log`'s fallback when printing fails (one line to stderr) | Hard to trigger without patching `print`; small and only a safety net. |
| Tests need a `config.yaml` to exist (`config.py` reads it at import) | CI makes one from `config.example.yaml` with `use_mock_data: true` (Part 7, `.gitlab-ci.yml`); the local CI run proved the same steps (6.4 item 44). |
| The Docker image in CI | CI has no Docker-in-Docker build step; the image was built and run by hand (6.4 items 42–43). |
| The `StaticFiles` mount at `/` | pytest doesn't need `frontend/dist`; the mount was checked with curl on :8001 (`/` → index.html, `/api/does-not-exist` 404, `/docs` 200; 6.2) and in the container (6.4 item 42). |
| The Docker image's contents (`serving/` copied in, 8a) | CI has no Docker; Rohit checked on 6 Nov that `ls /app/serving` in the image prints `server.py` (6.4 item 49). A full Method 2 build inside the container is not tested. Mock mode can't notice a missing `serving/` because it returns before the build step. |
| `MLOPS_CONFIG` on Cloud Run | Cloud Run is documented, not deployed; the override was checked with a one-line Python read of `config.example.yaml` (6.2). |
| The MOCK DATA chip (`App.jsx`) and the other 8a frontend text | No frontend tests, like the other sections; `vite build` and lint pass, and the chip is checked on screen in mock mode. |
| Part 9: the real `PipelineJob.list` time filter and `new_job_ids` against Vertex | Faked in SY1–SY2; checked live on 12 Nov (6.2: Vertex accepted `create_time>"…"` with microseconds) and with `>=` on 13 Nov over 8 batches (6.4 item 50). The same-second case itself (SY9) is faked; two real runs never shared an exact creation time. |
| Part 9: `get_pipeline_details` for an unfinished stored run (asks Vertex live) | Needs a running run; it is the pre-Part-9 code path, which P11 (pipelines) and the real runs cover. |
| Part 9 frontend (`PipelineTable.jsx` pagination, `buildQuery`'s local-day → UTC conversion, `CostPerPipeline.jsx`) | No frontend tests, like the other sections; clicked through on real data (12 Nov). The date conversion is the same logic `filterRuns` had. |
| Part 9: two Refresh clicks at the same time | Not handled specially; `INSERT OR REPLACE` keeps one row per run, so the worst case is fetching a run twice. One user, so not tested. |

---

## 7. Tech demo cheat sheet

### How to run
1. One-time GCP setup (owner-level rights): `gcloud config configurations activate <profile>` then `bash setup.sh <PROJECT_ID>`.
2. `cp config.example.yaml config.yaml` and fill in real values (or set `use_mock_data: true`).
3. ADC login (Rohit runs this): trial account `gcloud auth application-default login`; company account `gcloud auth login <COMPANY_ACCOUNT> --update-adc --force` (the company's Workspace admin blocks `application-default login`; `CLAUDE.md`), then restart uvicorn.
4. Backend: create the venv once with `uv venv --python 3.11` and `uv pip install -r backend/requirements.txt` (from build plan), then start it (from build plan):
   ```bash
   # Terminal 1, from the repo root
   cd backend && ../.venv/bin/uvicorn main:app --reload --port 8000
   # already inside backend/?  ../.venv/bin/uvicorn main:app --reload --port 8000
   # after editing config.yaml or switching ADC, restart uvicorn (--reload only watches .py files)
   ```
5. Frontend (from build plan):
   ```bash
   # Terminal 2
   cd frontend && npm run dev        # open http://localhost:5173
   ```
   First time only: `npm --prefix frontend install`.
6. Checks (repo root): `.venv/bin/pytest backend sdk -q` (237 tests: 221 backend + 16 SDK, all mock / pure / fake clients, no Google calls), `npm --prefix frontend run build`, `npm --prefix frontend run lint`, `curl -s http://localhost:8000/api/...`.
7. Mock vs real: `use_mock_data: true` → `mock_data.json`, no Google calls, works offline (a mock registration checks everything and writes nothing; a mock deploy checks everything, creates nothing and is "done" at the first poll); `false` → Vertex AI, BigQuery, Cloud Logging, Cloud Storage and Cloud Build via ADC.
8. Sample pipeline (costs money, Rohit runs): `.venv/bin/python pipelines/sample_pipeline.py [--fail] [--debug] [--name <name>]` (`--name`, Part 9a: the same steps under another pipeline name, e.g. `churn-prediction-pipeline`). `--fail` makes Train model fail on purpose; `--debug` sets the `log_level` pipeline parameter to DEBUG (default INFO), so the steps also write DEBUG lines. Needs `uv pip install -r pipelines/requirements.txt` (`kfp>=2.17.3`). Compile only, free: `.venv/bin/python -c "import sys; sys.path.insert(0, 'pipelines'); import sample_pipeline; sample_pipeline.compile_pipeline()"`.
9. Read a run's logs: in the portal, **Log Viewer** → pick the run (or `curl -s http://localhost:8000/api/logs/<JOB_ID>`); "Open in Cloud Logging" opens Logs Explorer with the same filter. Only the SDK lines, with gcloud (Rohit runs): `gcloud logging read 'jsonPayload.pipeline.pipeline_job_id="<JOB_ID>"' --project=<PROJECT_ID>`; add `AND severity=ERROR` for errors only, or `jsonPayload.component.task_name="train-model"` for one task. Saving gcloud output: `| cat > file` (snap gcloud can't write with `> file`).
10. Install the SDK elsewhere: `pip install ./sdk` (package `mlops-logger`, then `import mlops_logger`).
11. Register a model (free): portal → **Model Registry** → fill the form, choose a `.pkl` / `.joblib` (Scikit-Learn or XGBoost; save joblib without `compress`), "Register model". Same Model Name + a new Version = a new Vertex version. List: `curl -s http://localhost:8000/api/models`. Check (Rohit runs): `gcloud ai models list-version <model-name> --region=asia-south1`, `gcloud storage ls -l -r gs://<BUCKET>/registered-models/`.
12. Register with a custom predictor (Method 2): portal → **Model Registry** → "Method 2: custom predictor" → `predictor.py` (top-level `load(artifacts_dir)` and `predict(model, instances)`), `requirements.txt` (every package `==`, the framework at its Framework Version), the model artifact; leave the image empty for a Cloud Build build (~1 min, ~$0.006; Python 3.9–3.12) or give an Artifact Registry image with a tag (free). Sample: `examples/custom_model/`. Needs `build_service_account` in `config.yaml` and `setup.sh` section 6. Builds (Rohit runs): `gcloud builds list --region=<REGION>`.
13. Deploy a model (**costs money while deployed**: e2-standard-2 $0.0926/h per replica): portal → **Model Deployment** → choose Model, then Version, then type the Endpoint Name (choosing a Model resets Version and Endpoint Name), then the rest; "Deploy". The blue box polls every 15 s (Vertex needs 10–20 min); it turns green when done. A new name creates an endpoint (it then needs 100% traffic); an existing name deploys into it. Needs `prediction_pricing`, `endpoint_logs_dataset` and `pipeline_service_account` in `config.yaml`. List: `curl -s http://localhost:8000/api/deployments`. A new endpoint shows in the list only after 1–2 minutes and stays "NO MODEL DEPLOYED" until the deploy is done (Vertex lists a model only once it is ready); follow the blue box. Real times on 3 Nov: about 20 min (new endpoint), 13 min (second model).
14. Clean up after every session (Rohit runs; Module 6 will do this in the portal). The order matters (piece 7): list the deployed model IDs with `gcloud ai endpoints describe <ENDPOINT_ID> --region=asia-south1 --format="value(deployedModels[].id)"`; while other models stay, undeploy with the new split for them, e.g. `gcloud ai endpoints undeploy-model <ENDPOINT_ID> --region=asia-south1 --deployed-model-id=<IRIS_DEPLOYED_MODEL_ID> --traffic-split=<LGBM_DEPLOYED_MODEL_ID>=100` (without it: FAILED_PRECONDITION); the last model needs no split (`--deployed-model-id=<LGBM_DEPLOYED_MODEL_ID>`); then `gcloud ai endpoints delete <ENDPOINT_ID> --region=asia-south1 --quiet` (refused while any model is deployed), then `gcloud ai endpoints list --region=asia-south1` → "Listed 0 items.".
15. Manage endpoints (Part 6): portal → **Endpoint Management** → Details on an endpoint (models, traffic, cost, active predictions of the last 60 min) → Undeploy on a model (the dialog shows the traffic after undeploy; type the endpoint name exactly) → wait for the green box (polled every 15 s) → when no models remain, Delete endpoint. This replaces the `gcloud` clean-up in item 14; afterwards `gcloud ai endpoints list --region=asia-south1` (Rohit runs) must print "Listed 0 items.". Read-only: `curl -s http://localhost:8000/api/endpoints/<ENDPOINT_ID>`.
16. One container (Part 7; Rohit runs docker, `sudo` may be needed): `docker build -t mlops-portal .`; mock: `sed 's/^use_mock_data: false/use_mock_data: true/' config.example.yaml > config.mock.yaml` then `docker run --rm -p 127.0.0.1:8080:8080 -v "$PWD/config.mock.yaml:/app/config.yaml:ro" mlops-portal`; real: add `-v "$HOME/.config/gcloud/application_default_credentials.json:/adc.json:ro" -e GOOGLE_APPLICATION_CREDENTIALS=/adc.json` and mount `config.yaml` instead; open http://localhost:8080. Full guide: `DEPLOYMENT.md` section 6.
17. Run database (Part 9): the dashboard reads `runs.db` (repo root, git-ignored; `runs_database` in `config.yaml`). Click **Refresh** once before the demo (the first fill is slow: about 1 + 4 Vertex calls per run); after that a Refresh with nothing new is 1 call. To start again or after a price change: stop nothing, just `rm runs.db` and click Refresh. Every Vertex call prints `[Vertex AI call #N] …` in the uvicorn terminal.

### PRD coverage checklist
**Module 1: Pipeline Dashboard**
| PRD bullet | State | File |
|---|---|---|
| Display all pipeline runs | Done; since Part 9 from the local database, one page at a time (`TablePagination`) | `run_sync.get_pipeline_runs`, `run_store.list_runs`, `PipelineDashboard.jsx`, `PipelineTable.jsx` |
| 14 fields (name … project ID) | Done | `job_to_dict`, `COLUMNS` (`PipelineTable.jsx` since 9b) |
| Trigger Type (Manual / Scheduled / API) | Done (API needs our `trigger: api` label) | `work_out_trigger_type` |
| Search by pipeline name | Done (SQL `LIKE`, any case, since 9b) | `run_store.where_clause` |
| Filter by status | Done | `run_store.where_clause`, `PipelineToolbar.jsx` |
| Filter by creation date | Done (local day → UTC range in `buildQuery`) | `buildQuery`, `run_store.where_clause` |
| Refresh button | Done; since Part 9 it fetches only new and unfinished runs and shows how many Vertex calls it made | `handleRefresh`, `run_sync.refresh_runs` |
| Sort by latest execution | Done (by creation time, SQL `ORDER BY`) | `run_store.list_runs` |
| Execution graph (optional) | Done (Part 1d: task boxes in dependency order, coloured by status) | `task_dependencies`, `PipelineGraph.jsx` |
| Task names, task status | Done | `task_to_dict`, `PipelineDetails.jsx` |
| Machine type per task | Done | `machine_spec_of` (one `CustomJob.get` per step returns machine type, GPU type/count and boot disk; `machine_type_of` until 2c) |
| Runtime per task | Done | `task_to_dict` |
| Pipeline parameters | Done | `job_details_to_dict`, `ParametersTable` |
| Links to Cloud Logging | Done (run + each step) | `logging_url` |

**Module 2: Cost Analysis**
| PRD bullet | State | File |
|---|---|---|
| Connect to BigQuery, query billing export | Done | `billing.py` `query_billing_rows` |
| Filter Vertex AI records | Done (`service.description = 'Vertex AI'`) | `BILLING_QUERY` |
| Aggregate by Pipeline Run | Done | `summarize_billing_rows` |
| Aggregate by Pipeline ID | Done (by the `pipeline` label) | `cost_per_pipeline` |
| Aggregate by Time Window | Done (daily / monthly, last 90 days) | `daily_trend`, `monthly_trend` |
| Total / Compute / Storage / Network / Accelerator cost | Done | `summarize_billing_rows`, `ActualCostCards.jsx` |
| Currency, Billing Period | Done | same |
| Cost breakdown by task | Done as an allocation by estimated share | `allocate_to_tasks` |
| Daily / monthly cost trend | Done | `CostTrends.jsx` |
| Export to CSV | Done (per-step cost, daily trend) | `csv.js` |
| Estimate from machine type, CPUs, memory | Done | `compute_cost_per_hour` |
| Accelerator type and count | Done: read from each step's custom job (2c) | `machine_spec_of`, `accelerator_cost_per_hour` |
| Execution duration | Done | `estimate_task_cost` |
| Persistent disk size | Done: boot disk type and size read from each step's custom job; default disk if missing (2c) | `machine_spec_of`, `storage_cost_per_hour` |
| Region pricing | Partial: one region's prices (asia-south1) in config | `config.example.yaml` |
| Configurable pricing tables | Done; every price's key and use mapped in `docs/COST_PROOF.md` (Part 9d) | `pricing` in `config.yaml` |
| Cost per pipeline from the estimate (Rakesh, Part 9c; beyond the PRD's billing-only aggregate) | Done: runs, total, average per run; works without a billing export | `run_store.cost_per_pipeline`, `CostPerPipeline.jsx` |
| Estimated / compute / accelerator / storage cost, confidence | Done | `estimate_run_cost`, `CostBreakdown.jsx` |
| Actual, Estimated, Difference, % Error | Done | `compare_costs`, `ActualCostCards.jsx` |

**Module 3: Production Logging SDK (SDK: Part 3a; UI Integration: Part 3b)**
| PRD bullet | State | File |
|---|---|---|
| `initialize_logger`, `log_info`, `log_warning`, `log_error`, `log_exception` | Done (plus `log_debug`) | `sdk/mlops_logger.py` |
| GCP: Project ID, Region, Service Account | Done (project ID passed from `config.yaml` since `747bb0a`; region from the job resource name; service account from the metadata server) | `gcp_info` |
| Pipeline: Name, Run ID, Job ID, Template | Done (Run ID = billing ID, same as the dashboard) | `initialize_logger`, `parse_job_resource_name` |
| Experiment Name (if available) | Done as an argument; null when the run has no experiment | `initialize_logger` |
| Component: Name, ID, Task ID, Task Name | Done | `component_id_for`, KFP placeholders |
| Task Retry Count | Partial: field present, always null (Vertex doesn't tell a step its attempt number) | `initialize_logger` |
| Execution: Timestamp, Log Level, Duration, Hostname, Container Image | Done (image passed as an argument) | `build_entry`, `execution_info` |
| Machine Type | Partial: from the metadata server; null inside Vertex steps (GKE node); the portal shows it from the custom job | `execution_info` |
| Correlation ID, Trace ID, Request ID | Done (correlation = job ID by default; new trace ID per step; request ID null in batch steps) | `initialize_logger` |
| Custom metadata (Retailer, SKU, ...) | Done (init metadata merged with each call's keyword arguments) | `build_entry` |
| Write structured JSON logs | Done | `write_log` |
| Push logs to Cloud Logging | Done via stdout (Vertex forwards it; checked on a real run) | `write_log` |
| INFO / WARNING / ERROR / DEBUG levels | Done (`severity` = entry level) | `LEVELS` |
| Exceptions with stack traces | Done | `log_exception` |
| Execution context included automatically | Done (collected once at init) | `initialize_logger` |
| Configurable log verbosity | Done (`level` argument / `log_level` pipeline parameter / `--debug`; env var `MLOPS_LOG_LEVEL` overrides) | `resolve_level` |
| Reusable across all pipeline components | Done (standard library only; embedded with `embedded_artifact_path`; pip-installable) | `sdk/pyproject.toml`, `sample_pipeline.py` |
| UI: View recent logs | Done (newest 500 per run, shown oldest first; run level + every step) | `logs.py` `get_run_logs`, `LogViewer.jsx`, `LogTable.jsx` |
| UI: Filter logs by task | Done (Task dropdown: Run level + each step) | `filterEntries`, `LogToolbar.jsx` |
| UI: Search log messages | Done (any case, trimmed) | `filterEntries` |
| UI: Filter by severity | Done (minimum level on the entry's `severity`, like Logs Explorer) | `filterEntries`, `severityRank` |
| UI: View structured JSON payload | Done (click a row; stack trace repeated as text) | `LogPayloadDialog.jsx` |
| UI: Navigate to Cloud Logging | Done (one link per run with the viewer's filter; 1c's per-step links stay) | `pipelines.py` `logging_url`, `LogViewer.jsx` |

**Module 4: Model Registration (Method 1: Part 4a; Method 2: Part 4b)**
| PRD bullet | State | File |
|---|---|---|
| Simple interface to register models in Vertex AI Model Registry | Done (one section, Method 1 / Method 2 switch) | `ModelRegistry.jsx`, `ModelForm.jsx`, `CustomModelFiles.jsx`, `models.py`, `custom_models.py` |
| Method 1: upload Pickle (.pkl) / Joblib (.joblib) | Done (Scikit-Learn and XGBoost, which have prebuilt containers; compressed joblib rejected with a message) | `model_files.py`, `models.py` `register_model` |
| Method 2: custom prediction script, requirements file, optional container | Done (script parsed with `ast`, exact `==` pins, framework pin, artifact; optional Artifact Registry image) | `custom_model_files.py`, `custom_models.py` `register_custom_model` |
| Method 2: package the artifacts | Done (build context → Cloud Build image with `serving/server.py`, or the user's image; files in GCS `artifacts/` + `source/`) | `custom_image.py`, `upload_sources` |
| Method 2: register as a Vertex AI Custom Model | Done (custom container: image, `/predict`, `/health`, port 8080; same versions and labels as Method 1) | `models.register_in_vertex` |
| Metadata: Model Name, Display Name, Description | Done (Vertex model ID, display name, description) | `check_form`, `register_in_vertex` |
| Metadata: Framework, Framework Version, Python Version | Done (`framework` label; versions in `version_description`; serving image from the framework version) | `build_labels`, `version_description`, `serving_image` |
| Metadata: Artifact Location | Done (set by the portal: `gs://<BUCKET>/registered-models/<model>/<version>/artifacts`) | `model_paths` |
| Metadata: Labels, Tags | Done (tags = labels with an empty value) | `parse_labels`, `parse_tags`, `build_labels`, `split_labels` |
| Metadata: Owner, Version, Environment (Dev / QA / Prod) | Done (owner in `version_description`; version alias; `environment` label) | `check_form`, `register_in_vertex` |
| All metadata stored | Done (`metadata.json` with all 12 fields + Vertex IDs + file check + time) | `build_metadata`, `write_metadata` |
| Frameworks: Scikit-Learn, XGBoost, LightGBM, CatBoost, PyTorch, TensorFlow, Custom | Done: all 7 in the form; Method 1 registers Scikit-Learn and XGBoost, every framework can use Method 2 (its package must be pinned; Custom has no pin check); a LightGBM model was registered for real | `FRAMEWORKS`, `FRAMEWORK_LABELS`, `SERVING_IMAGES`, `FRAMEWORK_PACKAGES` |
| Workflow 1. Upload artifacts | Done (Method 2: three files + optional image) | `ModelForm.jsx` file picker, `CustomModelFiles.jsx`, `postForm` |
| Workflow 2. Validate files | Done (Method 1: extension, size, header, unsafe imports, framework classes, never unpickled; Method 2: `ast`, pins, framework pin, artifact, image URI, never run) | `model_files.py`, `custom_model_files.py`, `check_form` |
| Workflow 3. Upload artifacts to Cloud Storage | Done (version-folder guard + `if_generation_match=0`; clean-up on failure) | `upload_model_file`, `upload_sources`, `version_folder_used` |
| Workflow 4. Register model in Vertex AI Model Registry | Done (new versions via `parent_model`, newest default; Method 2 adds "Build container image" before it) | `register_in_vertex`, `build_image` |
| Workflow 5. Display registration status | Done (five steps for Method 1, six for Method 2; errors name their step; build log link) | `RegistrationStatus.jsx`, `steps` |
| Workflow 6. Store model metadata | Done (`metadata.json` next to the artifacts; Method 2 adds image, build, routes, predictor check, requirements) | `write_metadata`, `custom_record` |

**Module 5: Model Deployment (Part 5; real deploy on 3 Nov, piece 7)**
| PRD bullet | State | File |
|---|---|---|
| Deploy registered models directly from the application | Done (deployed for real on 3 Nov: `lgbm-iris` 1 and `iris-classifier` 2 into one endpoint, predictions `[0, 1, 2]`) | `ModelDeployment.jsx`, `deployments.py`, `vertex_deploy.py` |
| Config: Endpoint Name | Done (a new name creates an endpoint, an existing name deploys into it; two endpoints with the same name → 400) | `check_deploy_form`, `endpoints_called`, `create_endpoint` |
| Config: Machine Type | Done (the four priced types, price per hour shown in the form) | `prediction_pricing`, `DeploymentForm.jsx` |
| Config: Min / Max Replica Count | Done (Min ≥ 1; off: Max = Min; on: Max > Min) | `check_replicas`, `build_deployed_model` |
| Config: Autoscaling | Done (CPU target %, default 60) | `build_deployed_model`, `changedForm` |
| Config: Accelerator Type / Count | Done (T4 on N1; 1, 2 or 4) | `check_accelerator`, `build_deployed_model` |
| Config: Traffic Split | Done (Vertex SDK's rule; worked out before anything is created) | `traffic_split_after_deploy` |
| Config: Service Account | Done (default `mlops-pipeline-sa`; empty = Vertex's default); `mlops-pipeline-sa` reads the model files (checked in the real deploy) | `check_deploy_form`, `build_deployed_model` |
| Config: Region | Done (the config region only: a model deploys only in its own region) | `check_deploy_form`, `DeploymentForm.jsx` |
| Config: Log endpoint request response | Done (endpoint setting at creation, BigQuery `endpoint_logs`); rows arrive (1 row for the first real prediction; the table is created by Vertex) | `create_endpoint` |
| Dashboard: Endpoint Name, Endpoint ID, Model Name, Model Version, Machine Type, Replica Count, Region, Creation Time | Done (one row per deployed model; machine with its GPU; "2 (min 1, max 3)") | `endpoint_to_rows`, `DeploymentTable.jsx` |
| Dashboard: Deployment Status | Partial: DEPLOYED / NO MODEL DEPLOYED from the endpoint; a deploy in progress is shown by the progress box (Vertex lists a model only once it is ready, so the endpoint shows NO MODEL DEPLOYED during a deploy; seen in piece 7) | `endpoint_to_rows`, `DeployProgress.jsx` |
| Cost: Estimated Hourly / Daily / Monthly Cost | Done (per endpoint; × 24, × 730) | `deployment_cost`, `endpoint_costs`, `DeploymentCostTable.jsx` |
| Cost: Accelerator Cost | Done (per hour, on its own) | same |
| Cost: Current Machine Type, Replica Count | Done | `endpoint_costs` |
| Cost from configuration and runtime | Done (cost so far = hourly × time since deployed; assumes the current replicas) | `deployment_cost`, `seconds_since` |

**Module 6: Endpoint Management (Part 6; real check on 3 Nov)**
| PRD bullet | State | File |
|---|---|---|
| List deployed endpoints | Done (one row per endpoint from the shared `GET /api/deployments`: models with traffic, status, hourly cost) | `groupByEndpoint`, `EndpointTable.jsx` |
| View deployment details | Done (region, created, logging, cost, split, deployed models with machine, replicas, service account, deployed at) | `GET /api/endpoints/{id}`, `EndpointDetails.jsx`, `EndpointModelsTable.jsx` |
| Undeploy a model from an endpoint | Done (start-then-poll; the models that stay get the traffic; checked for real) | `undeploy_model`, `traffic_split_after_undeploy`, `start_undeploy` |
| Delete endpoint (if no models remain) | Done (button enabled only when empty; backend 409 otherwise, Vertex never called; checked for real) | `delete_endpoint`, `check_endpoint_empty` |
| Delete deployed model association | Done: the same Vertex call as undeploy (D1) | `undeploy_model` |
| Refresh deployment status | Done (Refresh button; the list reloads after each action; undeploy progress polled every 15 s) | `EndpointManagement.jsx` |
| Safety: Endpoint Name, Model Name, Traffic Percentage | Done (in the confirmation dialog, plus Endpoint ID and the traffic after undeploy) | `ConfirmDialog.jsx` |
| Safety: Active Predictions (if available) | Done (Cloud Monitoring, last 60 min; "Not available" if it can't be read; counts instances) | `prediction_series`, `predictions_by_model` |
| Safety: Confirmation dialog | Done (exact endpoint name typed; checked again by the backend) | `ConfirmDialog.jsx`, `check_confirmation` |

**Deliverables:** 1 Source code: Done for Modules 1–6 (including the PRD's optional execution graph, Part 1d). 2 Logging SDK: Done
(`sdk/`, pip-installable, 16 tests; used by the sample pipeline). 3 Infra /
config docs: Done (`DEPLOYMENT.md` sections 1–3, `setup.sh`, `config.example.yaml`). 4 Deployment
instructions: Done (`DEPLOYMENT.md` sections 4–9, `Dockerfile`, `.gitlab-ci.yml`). 5 README: Done
(`README.md`, `fa169e1`). 6 Sample config: Done (`config.example.yaml`, `config.mock.yaml` made
from it, `backend/mock_data.json`, `examples/custom_model/`). 7 Unit tests: Done for core backend
functionality (220 tests: 1 no-credentials mock-mode test, 11 for the Module 1 run and step mapping, 3 for the Module 1 execution graph, 42 for Module 2, 16 for the SDK,
19 for the Log Viewer backend, 59 for Model Registration (31 Method 1, 28 Method 2), 43 for Model
Deployment, 25 for Endpoint Management).

### Numbers and design decisions to know by heart
- **Pricing (asia-south1, USD/h, checked 29 Oct 2026):** e2-highmem-2 and e2-standard-4: $0.0301 per vCPU, $0.00404 per GB; n1-standard-4: $0.0436 per vCPU, $0.00585 per GB; NVIDIA T4 $0.4715; pd-ssd $0.000321 per GB; default disk 100 GB pd-ssd; run fee $0.03 per run.
- **Our steps:** e2-highmem-2 = 2 vCPU, 16 GB → $0.12484/h; + disk $0.0321/h = **$0.15694/h per step**.
- **Cost per step** = hourly price × runtime seconds / 3600. **Run** = sum of steps + $0.03 (fee inside Compute).
- **Confidence:** Low = a price missing; Medium = still running; High = finished and all prices known.
- **Currency:** the export is in INR; each row → USD with its own `currency_conversion_rate`; estimate and actual are compared in USD.
- **Difference** = estimate − actual (positive = estimate too high). **% error** = difference / actual × 100.
- **Per-task actual:** non-fee cost × (step estimate / sum of step estimates); fee on its own Run level row; if all estimates are 0, everything at Run level.
- **BigQuery:** `_PARTITIONTIME` filter; per run: creation date − 1 day to + 5 days (end exclusive); trends: last 90 days; `maximum_bytes_billed = 100,000,000` (~$0.0006 worst case); values as query parameters.
- **Status codes:** 404 wrong job ID; 502 Google problem; 200 with `actual_error` when only billing fails.
- **Logging SDK:** one JSON line per call on stdout → Cloud Logging (`ml_job`) → `jsonPayload`; `severity` = entry level (removed from `jsonPayload`, `execution.log_level` stays). Vertex's own `jsonPayload.levelname` is "INFO" for every stdout line: ignore it.
- **Entry groups:** `gcp`, `pipeline`, `component`, `execution`, `correlation`, `metadata` (+ `stack_trace` for `log_exception`). Levels DEBUG 10 < INFO 20 < WARNING 30 < ERROR 40; `MLOPS_LOG_LEVEL` > `level` argument > INFO.
- **IDs on Vertex:** `pipeline_run_id` = `{{$.pipeline_job_uuid}}` = the billing ID = dashboard Run ID (real run: `<RUN_ID>`); `task_id` = Vertex's numeric task ID; `component_id` = "comp-" + name with `_` → `-`; `correlation_id` = job ID; `trace_id` new per step.
- **Real run 31 Oct:** `--fail --debug`, 5 SDK lines (DEBUG, INFO, INFO, WARNING, ERROR), ERROR at 3.895 s, about $0.04.
- **SDK delivery:** `embedded_artifact_path` (kfp ≥ 2.17.3); production: wheel in Artifact Registry + `pip_index_urls`.
- **SDK-only filters (gcloud / Logs Explorer):** one run `jsonPayload.pipeline.pipeline_job_id="<JOB_ID>"`; one task `jsonPayload.component.task_name="<task>"`; level `severity>=WARNING`. The Log Viewer itself selects a run by resource labels instead (below).
- **Log Viewer filter:** `(resource.type="aiplatform.googleapis.com/PipelineJob" AND resource.labels.pipeline_job_id="<JOB_ID>") OR (resource.type="ml_job" AND (resource.labels.job_id="<step 1>" OR …))`; the API call adds `timestamp>="<create_time>" AND (…)` (else the client reads only the last 24 hours). OR binds tighter than AND, so every group is bracketed.
- **Log Viewer numbers (real failed run 31 Oct):** **169** entries, only **5** SDK lines; the uncaught traceback = **15** separate ERROR lines (the SDK: 1 entry with `stack_trace`); older run before the SDK: **28** "errors" of 119, none real; cap **500** newest per run, shown oldest first; page size **50 → 500** cut a load from ~7–9 s to ~4–5 s (the rest is Cloud Logging's ~2 s query); 163 distinct `insertId`s of 169 → row key `insert_id` + `timestamp`.
- **Model Registration (4a):** 30 tests for Method 1 (MF, MM, MA); real sample model **999 bytes** (0c's `model.pkl`, scikit-learn 1.5.2) → File Check "pickle, 999 bytes, modules: numpy, sklearn"; serving image **`sklearn-cpu.1-5`** (`<us|europe|asia>-docker.pkg.dev/vertex-ai/prediction/<sklearn-cpu|xgboost-cpu>.<major>-<minor>:latest`; sklearn 0.20–1.6, xgboost 0.82–2.1, listed 1 Nov 2026); max file **100 MB**; pickle header `0x80` + protocol 2–5; `metadata.json` 952 bytes.
- **Where metadata lives:** Model Name = Vertex model ID; Version = version alias (Vertex adds `default` to the newest); Framework / Environment = labels (+ `managed-by=mlops-portal`); Tags = labels with an empty value; Owner, Framework Version, Python Version = `version_description`; everything (12 PRD fields + Vertex IDs) = `metadata.json`. Labels: key 1–63 starting with a lowercase letter, value 0–63, a–z 0–9 `_` `-`, max 64.
- **GCS layout:** `gs://<BUCKET>/registered-models/<model>/<version>/artifacts/model.pkl|model.joblib` + `…/<version>/metadata.json`; upload with `if_generation_match=0` → 409 for an existing version.
- **Model status codes:** 400 "Validate files: …" (form or file), 409 version exists, 502 "<step> failed: …", 422 no file (FastAPI).
- **Model Registration Method 2 (4b):** **129** tests in total (27 new: CF10, CI5, CB3, CA9). Sample `lgbm-iris`: `predictor.py` **736 bytes**, `model.txt` **48,463 bytes**, `lightgbm==4.6.0` + `numpy==1.26.4`; local image **567 MB**, local build 57 s, predictions **[0, 1, 2]**. Cloud Build: **64 s** for the real v1 build; **$0.006 per build-minute** (`e2-standard-2`), **2,500 free build-minutes/month** per billing account; Artifact Registry **0.5 GB/month free**, then ~$0.10/GB-month. Timeouts: build 1,200 s (20 min), the portal waits up to 25 min, polling every **10 s**. Limits: predictor 1 MB, requirements 100 KB, artifact 100 MB, Python 3.9–3.12 for a build.
- **Method 2 contract:** `predictor.py` with top-level `load(artifacts_dir)` and `predict(model, instances)` (returns a list); every image answers **`POST /predict`** and **`GET /health`** on port **8080**; request `{"instances": [...]}`, answer `{"predictions": [...]}`; model files from `AIP_STORAGE_URI`. GCS: `registered-models/<model>/<version>/artifacts/<file>`, `source/predictor.py`, `source/requirements.txt`, `source/build-context.tar.gz` (only when built), `metadata.json`. Image: `<REGION>-docker.pkg.dev/<PROJECT_ID>/mlops-repo/<model>:<version>`. Steps: Upload artifacts, Validate files, Upload to Cloud Storage, **Build container image**, Register, Store metadata.
- **Severity:** always the entry's `severity` (DEFAULT if missing), never `jsonPayload.levelname`; the filter is a minimum (DEFAULT < DEBUG < INFO < NOTICE < WARNING < ERROR < CRITICAL < ALERT < EMERGENCY).
- **Model Deployment prices (5, asia-south1, online prediction, USD/h, checked 3 Nov 2026):** E2 $0.0301288 per vCPU, $0.0040376 per GB; N1 $0.042 / $0.006; T4 **$0.448** (training T4 is $0.4715). e2-standard-2 **$0.0925584/h** = **$2.2214/day** = **$67.5676/month**; e2-standard-4 $0.1851168; n1-standard-2 $0.129; n1-standard-4 $0.258. Billed per replica in **30-second** steps while deployed, even with no traffic; no disk charge; **730 h** per month (Google's convention). A forgotten e2-standard-2 uses the whole $12–15 budget in about **5.5 days**.
- **Endpoint cost:** hourly = (machine + GPUs) × replicas; daily × 24; monthly × 730; cost so far = hourly × time since deployed; replicas = available, else Min; unknown price → "Not available"; an empty endpoint costs 0; per endpoint = sum of its models.
- **Traffic split rule:** new model = key `"0"`; the old models share 100 − new, each rounded down, leftover 1% at a time in order; an empty endpoint needs 100. Example: `{1001: 70, 1002: 30}` + 25 → `{1001: 53, 1002: 22, "0": 25}`. A model at 0% is still deployed and billed.
- **Deploy facts:** quota `custom_model_serving_cpus` asia-south1 **4,500**, T4 **14**; the deploy takes **10–20 min** (real: about **20 min** for a new endpoint, **13 min** for the second model), polled every **15 s**; a new endpoint appears in Vertex's list after **1–2 min**; the real test cost about **$0.10**; endpoint name `^[a-z][a-z0-9_-]{0,62}$`; GPUs only on N1, count 1 / 2 / 4; target CPU 1–100 % (default 60); request-response logging → `bq://<PROJECT_ID>.endpoint_logs`, table `request_response_logging`, sampling 1.0. **172** tests (43 new: P6, T7, V14, R5 + 1, A10).
- **Deploy status codes:** 400 a form check ("<Field>: …"), "is not in the Model Registry", two endpoints with one name, "Traffic Split: …"; 422 wrong types (Pydantic); 502 "Could not read the model or endpoint from Vertex AI", "Create endpoint failed", "Start deployment failed" (with "was created and is empty" for a new endpoint), "Could not read the deployment status".
- **Endpoint Management (6):** undeploy = "delete deployed model association" (one Vertex call); split after undeploy = the remaining shares × 100 // their total, leftover +1 in order, all 0% → equal, last model → `{}`; example `{a: 53, b: 22, c: 25}` minus c → `{a: 71, b: 29}`. Active predictions = Cloud Monitoring `prediction_count`, last **60 min**, per deployed model; counts **instances** (real: 5 requests × 3 rows = **15**); failure → "Not available". Status codes: 400 bad ID / wrong typed name, 404 unknown endpoint or model, 409 delete with models (or Vertex FAILED_PRECONDITION), 422 no `confirm_name`, 502 other Google errors. Real check 3 Nov: about **$0.12**, ends with "Listed 0 items.".

- **Part 9 numbers:** 7 pipelines × 5 runs = 35 stored (6 new names + `sample-training-pipeline`; done 13 Nov); most expensive `sample-training-pipeline` $0.3558, cheapest `churn-prediction-pipeline` $0.2715 (6.4 item 50); a new batch of 4 = 9 calls; page sizes 5 / 10 / 25 / 50 (route allows 1–100, default 10); Refresh = 1 list call + per new or unfinished run 1 run get + 1 custom-job get per step that ran; real: 19 calls to fill 5 runs, 1 call when nothing changed; `sample-training-pipeline` estimate 5 runs, total $0.3558, average $0.0712.

### Security points
- ADC everywhere: no service account key files; `.gitignore` blocks `*-key.json` and `.env`.
- `config.yaml` (project, bucket, service account, billing table) is git-ignored; only `config.example.yaml` with placeholders is committed. `setup.sh` takes the project ID as an argument.
- Pipelines run as `mlops-pipeline-sa` with least privilege: `aiplatform.user`, `logging.logWriter`, `artifactregistry.reader` on the project; `storage.objectAdmin` only on our bucket.
- BigQuery query uses parameters (no SQL injection); the table name comes only from `config.yaml`.
- The run database (Part 9) also uses `?` / `:name` parameters for every value; only fixed words (`ASC` / `DESC`) and our own column names go into the SQL text. `runs.db` is git-ignored (`*.db`).
- `.claude/settings.local.json` (personal permissions) is git-ignored.
- Claude Code never runs gcloud / bq / gsutil or anything that costs money (`CLAUDE.md`).
- Uploaded models are **never unpickled** on the server: `model_files.py` reads the opcodes with `pickletools`, rejects imports of `os`, `subprocess`, `sys`, `socket`, `builtins.eval` / `exec` / `getattr` / `open` and similar, and checks the framework's classes are inside. Vertex AI loads the file in its own isolated serving container; only IAM-authenticated users can upload.
- A registered version's file can't be overwritten (`if_generation_match=0`, checked by Google); invalid labels are rejected, never rewritten.
- Method 2: the portal **never imports or runs** `predictor.py` (only `ast.parse`); requirements must be exact `==` pins from PyPI (no `-r`, `-e`, `--index-url`, URLs or paths); artifact names can't contain `/` or start with `.`.
- Cloud Build runs as its own service account **`mlops-build-sa`** with three rights only (`storage.objectViewer` on our bucket, `artifactregistry.writer` on `mlops-repo`, `logging.logWriter`), because `pip install` can run package code; not the default build account, not the Compute default account (Editor). The built image runs as a non-root user.
- Own images must be Artifact Registry images pinned by tag or digest; the version-folder guard stops one method from reusing a version the other registered.
- Deployed models run as **`mlops-pipeline-sa`** by default (least privilege), not as a person (the real deploy confirmed it can read the model files); leaving the field empty uses Vertex AI's default serving account. Request-response logs are written by the **Vertex AI service agent**, not by the portal, into a dataset the project owner created.
- The deploy form only accepts what has a known price and a valid shape: priced machine and GPU types, the config region, an endpoint name pattern (so the `display_name="…"` list filter can't be broken out of), a service-account email; Pydantic checks the body's types. The operation-status route accepts only digits for the IDs, because they go into a resource name.
- Nothing is created until every check and the traffic split have passed; Claude Code never sends a real deploy (it costs money; Rohit runs it).
- Undeploy and delete (Part 6): the backend re-reads the endpoint from Vertex and acts only on IDs (digits only, they go into resource names) and the typed endpoint name, which must match exactly (checked in the browser and again on the server); delete is refused while models remain; Claude Code never undeployed or deleted a real endpoint (Rohit did, from the portal).
- Container (Part 7): `config.yaml` and credentials are **never in the image** (`.dockerignore` drops `config.yaml`, `config.*.yaml`, `.env`, `*-key.json`); both are mounted read-only at run time, and the container runs as non-root UID 1000. On Cloud Run the attached service account replaces ADC and `config.yaml` is a Secret Manager file (documented only).
- Container port: the run commands publish `127.0.0.1:8080:8080`, so the portal (which has no login) is reachable from this laptop only, not from the network. Checked 11 Nov 2026 by Rohit in mock mode: `docker ps` shows `127.0.0.1:8080->8080/tcp`, the page answers 200 on localhost and the laptop's network address refuses the connection.
- CI (Part 7) has **no GCP variables or credentials**: it runs in mock mode, and `test_mock_mode.py` makes `google.auth.default` raise, so an accidental real call fails the test.

### Known limitations (with an honest answer)
| Limitation | Honest answer |
|---|---|
| The execution graph has no drawn lines | Built without a graph library (1d): columns in dependency order with `→` between them, and "after: a, b" on a task that waits for two or more, so branching pipelines stay readable. Our sample pipeline is a straight line of three steps. |
| Per-task actual cost is allocated, not measured | Billing rows have no step name; the screen says the cost is shared by estimated share. |
| Estimate is above actual (+30.41% on the mock run, +64.9% on a real trial run) | The fee matches exactly and the prices are right; the estimate counts Vertex's step runtime (about 11.7 machine-minutes), billing about 2.6, so most likely billing counts only machine running time, not provisioning and tear-down. Left unchanged on purpose; the Difference / % Error cards show how far to trust it (from qa-prep.md). |
| One region | Prices are for one region (asia-south1) in config; another region needs its own pricing block. |
| API trigger type depends on our own `trigger: api` label | Vertex AI only records schedules; nothing else marks API runs. |
| One `CustomJob.get` per step in details | Fine for 3-step pipelines; would be slow for very large pipelines. |
| Runs deleted in Vertex AI stay in `runs.db` (Part 9) | Refresh only adds and updates; `rm runs.db` and one Refresh rebuild it. |
| `runs.db` is local to one backend (Part 9) | Fine for a local demo; on Cloud Run the file is lost at a restart and one Refresh refills it; a shared deployment would use Cloud SQL with the same table. |
| Stored estimates use the prices of the day they were saved (Part 9c) | After changing `pricing:`, `rm runs.db` and Refresh; unfinished runs are re-priced on every Refresh anyway. |
| The first Refresh on an empty database is slow (Part 9) | About 1 + 4 Vertex calls per run (35 runs ≈ 140 calls); done once before the demo. |
| Template Name is `sample-training-pipeline` for every pipeline (Part 9a) | One template submitted under seven names; the dashboard shows what Vertex reports. |
| `pipelines.py` 271 lines | Already 252 before Part 9; the call counter and the database read were added, the Refresh logic went into the new `run_sync.py`. |
| A few `pipelines.py` paths have no unit test (still-running runs, the run-level log link, `job_details_to_dict` on a full job) | The Module 1 mapping itself is unit-tested since Part 1e (P1–P10 (pipelines): rows, steps, trigger type, durations, the exact log link, machine type); the leftovers use the current time or a full real job and are checked with curl on real runs. Full list in [6.5 Test gaps](#65-test-gaps). |
| Billing export lags up to a day | Screen shows "No billing rows for this run yet" instead of an error. |
| Cloud Run is documented, not deployed | DEPLOYMENT.md section 7 has the commands (image push, portal service account, config as a secret with `MLOPS_CONFIG`); the demo runs locally. |
| No Docker build in CI | It would need Docker-in-Docker; the image was built and run by hand (mock and real). |
| Portal has no login of its own | Runs locally; it acts with the ADC of whoever starts the backend. |
| Mock data region differs from the real region | Mock data is invented (`demo-project`); only billing amounts come from a real export. Since 8a the top bar shows a MOCK DATA chip whenever mock data is on, so the difference can't be mistaken for real data. |
| SDK `machine_type` is null inside Vertex steps | The metadata server returns nothing there (steps run on a GKE node); the portal's details view shows the machine type from the step's custom job. |
| SDK `task_retry_count` always null | Vertex doesn't tell a step its attempt number; the field is kept so the schema matches the PRD. |
| Log Viewer loads only the newest 500 entries of a run | Enough for our runs (the real failed run has 169); the screen says when the cap is hit and "Open in Cloud Logging" shows the rest. |
| Vertex's run-level events are not matched to steps | Vertex names tasks in its events by display name ("Train model"), so they stay under "Run level"; the step's own lines are matched exactly by custom job ID. |
| Log table times show whole seconds | It uses the shared `formatTime`; lines in the same second keep Cloud Logging's order, and the exact time is in the entry's JSON. |
| A Log Viewer load takes ~4–5 s on real data | One page of 500 removed the round trips; about 2 s is Cloud Logging's own query, plus ~1–2.7 s for the run's details from Vertex. Filters afterwards are instant (in the browser). |
| The Console link's time range is run creation → now | The Console needs a range; the end is "now" on purpose, because teardown lines arrive ~3 minutes after the run ends. For an old run the range is wide but the filter keeps it to that run. |
| SDK embedded with `embedded_artifact_path`, not installed from a package repo | Fine for a demo; production would publish the wheel to Artifact Registry (`pyproject.toml` is ready). |
| Template and image are literals in each step | Only the function's code runs in the container; a comment says they must match `@dsl.pipeline` and `BASE_IMAGE`. The pipeline name is a step input since 9a, because it changes with `--name`. |
| `project_id` fix (`747bb0a`) not yet seen on a real run | Compiled and unit-tested (S16); before it, the logs showed the project number because Vertex's env var holds the number. |
| Two PENDING steps can show out of order in the details dialog | `oldest_first` puts not-started steps last but doesn't order them among themselves; they get their real order once they start. Left as is. |
| `mlops_logger.py` 210 lines, `sample_pipeline.py` 276 (245 before 9a's `--name`) | Over the ~200-line rule on purpose: the three `initialize_logger` calls are written out in full so each step reads on its own. |
| The pickle scan is not complete | It doesn't simulate the whole pickle stack, so a hand-crafted file can still fool it (e.g. `POP` before `STACK_GLOBAL`), and joblib's embedded numpy part isn't scanned (`scan_complete` false, shown in the UI). The real protection: the server never loads the file, Vertex loads it in its own isolated container, and only IAM-authenticated users can upload. |
| Method 1 serves only Scikit-Learn and XGBoost | Only they have prebuilt Vertex containers that load `.pkl` / `.joblib`; LightGBM, CatBoost, PyTorch, TensorFlow and Custom get a clear 400 pointing to Method 2 (Part 4b). |
| The model list shows one row per model | It shows the default (newest) version; all versions are in the Console (`gcloud ai models list-version`). |
| The mock list doesn't change after a mock registration | Mock mode checks everything but writes nothing; the result screen shows what would be stored. |
| Compressed joblib files are rejected | They can't be scanned without decompressing; the message says to save with `joblib.dump(model, path)` without `compress`. |
| Registration runs inside the request (about a minute) | Fine for one user; `sync=True` keeps it simple and the UI shows a progress bar. A job queue would be the production step. |
| `models.py` 230 lines, `model_metadata.py` 226, `custom_models.py` 217 | Over the ~200-line rule on purpose (4a D7, 4b D6): keyword arguments one per line, constants with their source comments, and Method 2's steps kept in one readable file. |
| An own container image is not checked until deploy | Only its URI format is checked; Vertex pulls the image when it is deployed (Part 5), so a wrong image shows up there. Built images are checked by the Dockerfile and the local Docker run. |
| Method 2 runs inside the request (~2–3 min with a build) | One request does upload, build and register; if the browser drops, the server still finishes. A job queue with polling would be the production step. |
| Cloud Build / Vertex / GCS calls are checked live, not by automatic tests | Like Method 1; the Cloud Build call has fake-client tests (CB1–CB3), all checks are unit-tested and the route runs in mock mode. |
| If waiting for a build fails for another reason, the clean-up can delete the build context while the build starts | Found with the 404 before `7807fd4`; the error message carries the build log link, and the version can be tried again. |
| Requirements must be exact pins | On purpose: the same versions at every build, and the framework pin must match the form. |
| PyTorch `.pt` files are not scanned | Only `.pkl` / `.joblib` artifacts get 4a's opcode scan; other artifacts are checked by name and size, and they are only loaded inside the serving container. |
| A page reload loses the deploy progress box | The browser holds the operation ID; after a reload the deploy still runs on Vertex, and Refresh shows the model once it is deployed (the box says "You can leave this page and use Refresh later"). |
| Deployment cost is an estimate from list prices | There is no company billing export (Module 2); the cost uses on-demand list prices from `config.yaml`, and cost so far assumes the current replica count since the model was deployed (the caption says so). |
| Only four machine types, one GPU type, one region | On purpose: every deployment has a known price, and a model deploys only in its own region. Adding a machine = one line in `prediction_pricing`. |
| A page reload loses the undeploy progress box | Like the deploy box: the undeploy still runs on Vertex, and Refresh shows the model gone once it is done. |
| Active predictions count instances, not requests, and can lag a few minutes | That is how Cloud Monitoring's `prediction_count` works (real check: 5 requests of 3 rows → 15); the caption says the window and the lag. |
| The new split after undeploy is proportional, not chosen by the user | Simple and safe: Vertex needs a split, and keeping the ratio is what the user had; a different split = deploy again with a new percentage. |
| `EndpointManagement.jsx` 206 lines | Slightly over the ~200-line rule on purpose (Part 6 D6): everything display-only already moved out; the rest is the section's data and actions. |
| If starting the deploy fails after a new endpoint was created, the empty endpoint stays | The error says so ("was created and is empty; an empty endpoint costs nothing"); it can be reused by name or deleted with `gcloud`. |
| A model left at 0% traffic is still billed | Vertex keeps it deployed; the form's helper text says so. |
| Deployment Status shows only DEPLOYED / NO MODEL DEPLOYED | The status comes from the endpoint's deployed models, and Vertex lists a model only once it is ready: in the real deploy the endpoint showed NO MODEL DEPLOYED for the whole deploy. The progress box follows the deploy operation instead, so the user still sees it running. |
| A new endpoint appears in the dashboard 1–2 minutes after it is created | Vertex's endpoint list lags behind (seen in piece 7); the progress box shows the deploy from the first second, and Refresh shows the endpoint a little later. |
| Endpoints are found by display name | Vertex allows the same display name twice; the portal then answers 400 "use another name" instead of guessing. |
| `ModelDeployment.jsx` 209 lines, `deployments.py` 207 | Slightly over the ~200-line rule on purpose (Part 5 D9): the progress alerts and every Google call already moved out; the rest is the section's state and the routes' messages. |
| The first commit `0a17f36` contains the trial project ID | Removed from all current files in `8321aee`; it is still in Git history. It's an ID, not a credential. |
| The company email was in `CLAUDE.md` in Git history (commit `ad31cad`, replaced by a placeholder in `2e45a0c`) | Both commits are on GitLab and GitHub; not rewritten (Rohit's decision on 6 Nov). It is an address, not a credential. A full-history search on 6 Nov found no project ID, bucket, service account, billing table, key or token in any commit. |
| The company project has no billing export | The owner confirmed it on 28 Oct and `bq ls` on 6 Nov shows only `endpoint_logs`; real-mode Cost Analysis there shows the estimate (Approach 2). The trial project's export gave the +64.9% comparison. |
| The pickle scan is a denylist; Region is one fixed value; trends cover a fixed 90 days | Raised in the 6 Nov audit and left as they are on purpose (not approved for change): the portal never loads the file and serving runs as a least-privilege account; the model's own region is the only valid one; the PRD's "time window" is the 90-day trend. |

### 2-minute walkthrough script
1. **Problem (15 s):** MLOps engineers jump between Console pages to see pipeline runs and what they cost. This portal puts runs, details, logs and costs on one page.
2. **Architecture (10 s):** React + Vite in the browser; Vite proxies `/api` to FastAPI; FastAPI talks to Vertex AI and BigQuery with Application Default Credentials; all settings in a git-ignored `config.yaml`; mock mode for offline demos and tests.
3. **Pipeline Dashboard (15 s):** all 14 PRD columns; search, status and date filters, sort, refresh; pages from the local database with zero Vertex calls, and Refresh fetches only new and unfinished runs (the green line shows the call count; Part 9). Click the failed run: parameters, the execution graph (it shows why save-model never ran: train-model before it is red), steps with machine type and runtime, and a link straight to its logs in Cloud Logging.
4. **Cost Analysis (15 s):** the estimate from a configurable pricing table, with confidence (prices proved in `docs/COST_PROOF.md`); the estimated cost per pipeline (runs, total, average); the exact cost from the billing export in INR and USD; difference and % error; per-step cost with the run fee on its own row; daily / monthly trends; CSV export.
5. **Logging SDK (10 s):** every pipeline step calls `initialize_logger` once and `log_info` / `log_exception`; each call is one JSON line that lands in Cloud Logging with project, run, task, machine and trace fields.
6. **Log Viewer (15 s):** pick the failed run: 169 lines oldest first; Minimum severity Error, Task train-model; click "Training failed" for the JSON payload and the readable stack trace; "one Cloud Logging call per run, filters in the browser", "severity, not levelname"; the old run has 28 "errors", none real, because without the SDK a crash is 15 separate lines.
7. **Model Registry (15 s):** register the sample `model.pkl` as a new version: five DONE steps, Vertex version, File Check "pickle, 999 bytes, modules: numpy, sklearn", the stored metadata; the same version again → 409; then switch to Method 2: `lgbm-iris` with its predictor, requirements and the v1 image → six steps with "SKIPPED (own image)"; "the server never unpickles an upload and never runs a predictor"; "the build runs as its own least-privilege service account".
8. **Model Deployment + Endpoint Management (15 s):** the dashboard with the 9 PRD columns and the cost per endpoint (hourly, daily, monthly, accelerator, so far) from prediction list prices; deploy into an existing endpoint at 50% → "3001: 40%, 3002: 10%, this model: 50%", the progress box polling every 15 s; "billed per replica every 30 seconds while deployed, so the cheapest machine is the default and every endpoint is undeployed after a session". If asked: deployed for real on 3 Nov (two models at 50 / 50, every prediction [0, 1, 2], the logging row in BigQuery, about $0.10, then removed). Then Endpoint Management: open churn, Undeploy v1 → "Traffic after undeploy: 3001: 100%", type the exact name, green; "the backend re-reads the endpoint and checks the name again".
9. **Production-minded points (10 s):** least-privilege service accounts, no key files, BigQuery partition filter and 100 MB cap, parameterised SQL, clear 404 / 502 errors, billing problems never hide the estimate, logging never breaks a step, uploads never unpickled, predictors never run, versions never overwritten, nothing deployed until every check passes, 237 tests with hand-checked values.

---

## 8. Notes changelog
| Date | Part added | Commit of the notes update |
|---|---|---|
| 30 Oct 2026 | First version: 0a, 0b, 0c, 0d, 0e, 1a, 1b, 1c, 2a, 2b | `ea65c94` |
| 30 Oct 2026 | New section 6 "Testing & verification" (test inventory with hand calculations, outputs re-run at `ea65c94`, checks per part, cloud checks to paste, test gaps). Changed earlier sections: every part's "Tests & checks" now links to section 6; "reason not recorded" spots filled from qa-prep.md and the build plan (Vite, MUI, Recharts, axios and nothing else still open); backend and frontend start commands added to the cheat sheet; cheat sheet and changelog renumbered to 7 and 8 | `b97503c` "0f: testing & verification section in dev notes", plus `daec022` (adds `docs/DEV_NOTES.md` itself to the file map; missed in `b97503c` because the copied file arrived late) |
| 30 Oct 2026 | Filled the last four "why" spots (Vite, MUI, Recharts, fetch vs axios; from Rohit). Rebuilt 6.4 from Rohit's shell history: commands per item with placeholders, "Ran successfully on …" + evidence for setup.sh, pipeline submits, real bq queries and piece 6 (not re-run), and real outputs R1–R17 of the read-only checks Rohit re-ran at about 13:55 IST | the `0f:` commit "fill open reasons and cloud outputs in dev notes" |
| 31 Oct 2026 | Part 3a: new build-log section "Part 3a: Logging SDK" (incl. what the real 31 Oct run showed and the running-run check for 1c). Updated: header (covers 0a–3a), section 1 module status, connections map (step → stdout → Cloud Logging `ml_job`, metadata server), file map (3 `sdk/` files, 45 files; `.gitignore`, `pipelines/*` and this file's commit lists), new SDK and pipeline dependency tree, part-relations rows 0c and 3a, test inventory S1–S16, fresh 3a outputs in 6.2 (53 passed, lint, compile + spec check; curl not run because uvicorn wasn't running), 6.3 row 3a, 6.4 items 12–13, test gaps, cheat sheet (how to run with `--debug`, Module 3 checklist, numbers, limitations, walkthrough). No earlier section's code changed, so no earlier section was rewritten; the `setup.sh` / `sample_pipeline.py` test-gap row was split in two | `3a: dev notes`, plus `3a: dev notes: exact logging commands from Rohit's terminal` (6.4 item 13 now has the two commands exactly as Rohit ran them) |
| 1 Nov 2026 | Part 3b: new build-log section "Part 3b: Logging Viewer" (decisions D1–D6, real-data findings, browser checks, demo lines). Updated: header (covers 0a–3b, 50 commits), section 1 (portal features, module 3 Done, `google-cloud-logging` now used, new "query per filter change" alternative), connections map (`logs.py` route, FastAPI → Cloud Logging read, mock `logs`, the Log Viewer's Console link), file map (7 new files, 52 files; `config.py`, `main.py`, `pipelines.py`, `mock_data.json`, `api.js`, `format.js`, `CostAnalysis.jsx`, `LogViewer.jsx` and this file's rows), backend and frontend dependency trees, part-relations rows 1b, 1c, 2b and a new 3b row, test inventory L1–L12 and A1–A7 (logs) with setup notes, fresh 3b outputs in 6.2 (72 passed, 19 new tests by name, lint, build, real-mode curl on :8000), 6.3 row 3b, 6.4 item 14, test gaps (`read_log_entries`, Log Viewer browser logic), cheat sheet (how to run, Module 3 UI checklist all Done, deliverables, numbers, five 3b limitations replacing "No log viewer", walkthrough step 6 with timings rebalanced to 2 minutes). Fixed because the code they described now exists and works differently: the 3a row's "Reused by" in section 5 and the cheat-sheet line "Filters for 3b" both predicted that 3b would select a run by `jsonPayload.pipeline.pipeline_job_id`; 3b uses resource labels (D1), so both now say so. The 3a build-log section itself was not changed. Also replaced the real run's billing ID and task ID, written out in the 3a section, 6.4 item 13 and the cheat sheet on 31 Oct, with `<RUN_ID>` / `<TASK_ID>` (no real IDs in the notes) | `3b: dev notes`, plus `3b: dev notes: exact filter command and the Cloud Logging link check` (6.4 item 14 now has the exact command that built the filter file and the failed `> file` first try; new item 15: the viewer's Cloud Logging link checked in Logs Explorer) |
| 1 Nov 2026 | 0g noted only: the company GitLab was connected and its starter README merged (`bcaebd3` "Initial commit" from GitLab, merged in `2761454` "0g: connect company GitLab (merge starter README)"). Its build-log section, the `README.md` file-map row and the README deliverable line come later from another chat | `3b: dev notes` |
| 1 Nov 2026 | Part 4a: new build-log section "Part 4a: Model Registration (Method 1)" (decisions D1–D8, real registrations, browser checks, cost, demo lines, panel questions). Updated: header (covers 0a–4a, 57 commits; `<OWNER_EMAIL>` placeholder), section 1 (portal features, module 4 Partial, `google-cloud-storage` now used, new `python-multipart` row, new "load the pickle to check it" alternative), connections map (`models.py` and its two helper files, FastAPI → Cloud Storage and → Vertex AI Model Registry, mock `models`, `postForm`), file map (9 new files, 61 files; `config.py`, `main.py`, `requirements.txt`, `pipelines.py`, `mock_data.json`, `api.js`, `format.js`, `ModelRegistry.jsx` and this file's rows), backend and frontend dependency trees, part-relations rows 0c, 1a, 3b and a new 4a row, test inventory MF1–MF10, MM1–MM12, MA1–MA8 with setup notes, fresh 4a outputs in 6.2 (102 passed, 30 new tests by name, lint, build, real-mode curl of `/api/models` on :8000, the earlier :8001 checks), 6.3 row 4a, 6.4 items 16–19, test gaps (`models.py` Google calls, Model Registry frontend), cheat sheet (how to run, Module 4 checklist, deliverables, numbers, security, seven 4a limitations, walkthrough step 7 with timings rebalanced to 2 minutes). No earlier section's code changed, so no earlier section was rewritten | `4a: dev notes` |
| 3 Nov 2026 | Part 4b: new build-log section "Part 4b: Model Registration (Method 2)" (decisions D1–D8, real checks, problems incl. the Cloud Build 404 and the clean-up race, cost, demo lines, panel questions). Updated: header (covers 0a–4b, 66 commits; `<BUILD_ID>`, `<REGION>` placeholders), section 1 (portal features, module 4 Done, `google-cloud-build`, new Cloud Build + Artifact Registry row, two new alternatives), connections map (`custom_models.py` and its two helper files, FastAPI → Cloud Storage for Method 2, → Cloud Build, Cloud Build → Storage / Artifact Registry / Logging as `mlops-build-sa`), file map (13 new files, 74 files; `config.example.yaml`, `setup.sh`, `config.py`, `main.py`, `requirements.txt`, `pipelines.py`, `mock_data.json`, `model_metadata.py`, `models.py`, `test_models_api.py`, `api.js`, `ModelRegistry.jsx`, `ModelForm.jsx`, `RegistrationStatus.jsx` and this file's rows), backend and frontend dependency trees, part-relations rows 1a, 4a and a new 4b row, test inventory CF1–CF10, CI1–CI5, CB1–CB3, CA1–CA9 with setup notes (102 → 129), fresh 4b outputs in 6.2 (129 passed, 27 new tests by name, lint, real-mode curl of `/api/models` on :8000, the earlier :8001 check), 6.3 row 4b, 6.4 items 20–27, test gaps (`custom_models.py` Google calls, `serving/server.py`, own images, Method 2 frontend), cheat sheet (how to run item 12, Module 4 checklist Done, deliverables, numbers, security, eight 4b limitations, walkthrough step 7). Fixed because the code they describe changed in `59872e7` / `b69cff8` / `8389536`: in the Part 4a section, `model_to_dict` now lives in `model_metadata.py` (no more `pipelines.last_part`), the form fields come from `metadata_form` via `Depends`, the version-folder guard runs before the upload, `sendRegistration` builds the request, and `models.py` / `model_metadata.py` are 230 / 226 lines (short notes added, the 4a text kept); file-map rows `pipelines.py` and `models.py` and part-relations rows 1a and 4a no longer list `last_part`; MA1 now expects three mock models and MA2 asserts `registration_method`; the cheat-sheet line "Model Registration (4a): 102 tests" now says 30 Method 1 tests; the known-limitations size row now gives the current sizes | `4b: dev notes` |
| 3 Nov 2026 | Part 5 (draft, pieces 1–6): new build-log section "Part 5: Model Deployment" (decisions D1–D10, commits `3375973` … `0224cbc`, data flow with JSON shapes, key functions, mock browser checks, problems incl. the company-ADC refresh, demo lines, panel questions); every spot that needed the real deploy was marked as waiting for piece 7 until piece 7 (next row). Updated: header (covers 0a–5, 75 commits; `<COMPANY_ACCOUNT>`, `<ENDPOINT_ID>` placeholders), section 1 (portal features, module 5 status, `aiplatform_v1` and Pydantic, two new alternatives), connections map (`deployments.py` and its three helper files, FastAPI → Vertex AI endpoints, endpoint → BigQuery logging, `postJson`, mock `deployments` / `model_versions`, `prediction_pricing`), file map (12 new files, 86 files; `CLAUDE.md`, `config.example.yaml`, `config.py`, `main.py`, `mock_data.json`, `costs.py`, `api.js`, `format.js`, `StatusChip.jsx`, `CostAnalysis.jsx`, `CostBreakdown.jsx`, `ActualCostCards.jsx`, `CostTrends.jsx`, `ModelDeployment.jsx` and this file's rows), backend and frontend dependency trees, part-relations rows 1c, 2a, 2b and a new row 5, test inventory P1–P6, T1–T7, V1–V14, R1–R5 + `seconds_since`, A1–A10 (deploy) with setup notes and prices (129 → 172), fresh Part 5 outputs in 6.2 (172 passed, 43 new tests by name, lint, build, the :8001 / :8000 curl checks), 6.3 row 5, 6.4 items 28–31 (piece 0) and 32–37 (piece 7, pending), test gaps (`vertex_deploy.py` real calls, Model Deployment frontend), cheat sheet (how to run 13–14, Module 5 checklist, deliverables, numbers, security, nine limitations, walkthrough step 8 with timings rebalanced to 2 minutes). Fixed because the code they describe changed in `1e83d07`: the Part 2a key-functions row and the Part 2b "Link to other parts" now say `formatCost` lives in `format.js`; the part-relations row 2b no longer says "Module 5 later". Fixed because it was out of date: cheat-sheet "How to run" item 3 now gives the company ADC route (`application-default login` is blocked, `CLAUDE.md` line from `ad31cad`). The old **848 kB** bundle size: it appears only in dated records (the 30 Oct build output, the 1 Nov "848 → 853 kB" note and the 6.3 row 2b), which were kept as recorded; the 30 Oct output and the 6.3 row 2b now add that the bundle is 899.84 kB at `0224cbc` | `5: dev notes` |
| 3 Nov 2026 | Part 5, piece 7 (Rohit's real deploy, 3 Nov, about $0.10): every spot waiting for the real deploy filled in. Part 5 section: status, approach item 7, D6 and D7 answered, "What the real deploy showed" (first deploy times, endpoint-list lag, NO MODEL DEPLOYED during a deploy, dashboard = P1 / P2, `describe`, predictions, logging row, second model at 50%), three new Problems (clean-up order with FAILED_PRECONDITION and the refused delete; list lag; `value(...)` format), actual cost, link to Module 6, demo line and three panel answers. Updated: header (placeholders `<LGBM_DEPLOYED_MODEL_ID>`, `<IRIS_DEPLOYED_MODEL_ID>`), section 1 module 5 Done, connections map (logging rows), part-relations row 5 (Module 6's undeploy needs the split for the remaining models; delete must refuse endpoints with models), 6.2 (re-run at `0224cbc`: 172 passed, lint clean, real `/api/deployments` empty after the clean-up), 6.3 row 5, 6.4 items 28–31 (exact piece 0 commands and outputs) and 32–37 (results), test gaps (own image, `vertex_deploy.py`, Model Deployment frontend), cheat sheet (How to run 13–14 with the clean-up order, Module 5 checklist, deploy facts, security, limitations: "No prediction on Vertex yet" dropped, Deployment Status reworded, endpoint-list lag added; walkthrough step 8). No code changed, so no earlier section was rewritten | `5: dev notes` |
| 3 Nov 2026 | Part 6: new build-log section "Part 6: Endpoint Management" (decisions D1–D6, commits `8b40b0c` … `a43239f`, data flows with JSON shapes, key functions, mock browser check, Rohit's real check, problems incl. the lazy `aiplatform.Endpoint` 500, demo lines, panel questions). Updated: header (covers 0a–6, 82 commits), section 1 (portal features, module 6 Done, `google-cloud-monitoring` and the new client calls, two new alternatives), connections map (`endpoints.py`, Part 6 Vertex / Monitoring flow and row, `deleteJson`, mock `prediction_counts`), file map (7 new files, 93 files; `requirements.txt`, `main.py`, `config.py`, `mock_data.json`, `deployment_rules.py`, `deployment_rows.py`, `vertex_deploy.py`, the two test files, `api.js`, `format.js`, `StatusChip.jsx`, `DeploymentTable.jsx`, `EndpointManagement.jsx` and this file's rows), dependency trees, part-relations row 5 and a new row 6, test inventory U1–U9, P1 (predictions), E1–E13 + the no-counts test (172 → 196), fresh Part 6 outputs in 6.2 (196 passed, 24 new tests by name, lint, build 910.05 kB, the :8001 curl checks), 6.3 row 6, 6.4 items 38–41, test gaps (Part 6 real calls, Endpoint Management frontend), cheat sheet (How to run 6 and new 15, Module 6 checklist, deliverables, numbers, security, limitations, walkthrough step 8). Fixed because the code it describes changed: the limitation "Undeploy and delete are not in the portal yet" was replaced (Part 6 built them). Corrected afterwards in `f03e81e`: section 1's Module 5 bullet no longer says the real deploy is "still to be run" (it ran on 3 Nov, Part 5 piece 7) | `6: dev notes` |
| 4 Nov 2026 | Part 7: new build-log section "Part 7: Final deliverables" (decisions D1–D6, commits `6390423` … `35d664b`, problems incl. the unquoted YAML colon amended into `88c0e7a` and the denied `rm -rf`, demo lines, panel questions); new section "Part 0g: Company GitLab remote" (merge `2761454`, protected `main`, no runners; token: fine-grained personal access token limited to this one project, permission Repository → Code only (read/push), expires 1 Dec 2026; typed in the terminal at push time, never stored in a file (git credential cache, 1 hour, in memory)). Updated: header (covers 0a–7, 92 commits), connections map (container row, `MLOPS_CONFIG` in the config row), file map (5 new files + `README.md`, 99 files; `.gitignore`, `main.py`, `config.py`, this file's rows), part-relations rows 0g and 7 (row 6's "Reused by"), test inventory M1 (196 → 197), fresh Part 7 outputs in 6.2 (pytest, lint, build, :8001 curl, `MLOPS_CONFIG`, YAML check), 6.3 row 7, 6.4 items 42–44 (Rohit's container check, local CI run), test gaps (CI config row rewritten; Docker in CI, the mount, `MLOPS_CONFIG`), cheat sheet (How to run 16, deliverables 3–7 Done, security, limitations). Fixed because what it describes changed: the limitation "No README, deployment guide or CI yet" was replaced, and the 0g changelog row's "comes later" is now done | `7: dev notes` |
| 4 Nov 2026 | Part 7 CI follow-up: instance runners switched on for the GitLab project, pipeline #6535 on `c0ac495` passed (#6534 pending before that, cancelled). Changed because the facts changed: D4 rewritten (planned local run → shared runners), 0g's runner bullet, file-map `.gitlab-ci.yml` row, part-relations row 7, link-to-other-parts line, the "CI pending" panel question, 6.4 item 44's purpose, new 6.4 item 45, the Docker-in-CI test gap; the limitation "CI pipelines stay pending" removed. Also corrected `.gitlab-ci.yml`'s header, README "Tests and CI" and DEPLOYMENT.md section 8 | `7: CI runs on the company's shared GitLab runners (pipeline #6535 passed)` |
| 4 Nov 2026 | Part 1d: new build-log section "Part 1d: Execution graph" (decisions D1–D5, commits `cdda664` and `327313f`, data flow, key functions, real read-only check and Rohit's screen check, two small problems, demo line, panel questions), placed after Part 1c. Updated: header (dates, 1d commits), section 1 (Module 1 Done incl. the graph), connections map (one-run row: `depends_on` from the spec's DAG), file map (101 files; new rows `PipelineGraph.jsx` and `test_pipeline_graph.py`; rows `pipelines.py`, `mock_data.json`, `StatusChip.jsx`, `PipelineDetails.jsx`), frontend dependency tree, part-relations row 1c and a new row 1d, section 6 intro, test inventory G1–G3 (and the stale count "196" corrected to 200 with the M and G IDs listed), fresh 1d outputs in 6.2 (200 passed, lint, the real script and :8001 curl), 6.3 row 1d, test gaps (`pipelines.py` row; new execution-graph frontend row), cheat sheet (How to run 6: 200 tests; PRD checklist: execution graph Done; deliverables; the limitation "No execution graph" replaced by "no drawn lines"; walkthrough step 3: the graph shows why save-model never ran; walkthrough step 9: "172 tests" → "200 tests", the only stale current total; the other 172 / 196 / 197 counts are dated records and were kept). Fixed because the code they describe changed: Part 1c's note that the graph was not built and its "Link to other parts" now point to 1d (the 1c text otherwise kept). Deadline: no "6 Nov" deadline text was found in this file, so nothing to change to "16 Nov" here (`CLAUDE.md` already says 16 Nov, committed in `cdda664`) | `1d: dev notes` |
| 4 Nov 2026 | Part 1e: new build-log section "Part 1e: Unit tests for the Module 1 mapping" (decisions D1–D5, commit `6bc951f`, what each test pins down, the `bad interpreter` / lock-file problems, demo line, panel questions), placed after Part 1d. Updated: header (dates, 1e commit), file map (102 files; new row `test_pipelines.py`), part-relations new row 1e, test inventory P1–P10 (pipelines) with the "(pipelines)" naming rule and setup notes (200 → 210), fresh 1e outputs in 6.2 (210 passed on the laptop, the 10 new tests by name, lint), 6.3 row 1e, test gaps (the `pipelines.py` row now lists only what is still untested), cheat sheet (How to run 6, deliverable 7 and walkthrough step 9: 200 → 210 tests; "Module 1 mapping has none yet" removed). Dated 172 / 196 / 197 / 200 counts kept as recorded. No app code changed, so no earlier section was rewritten | `1e: dev notes` |
| 4 Nov 2026 | Part 1e CI follow-up: new 6.4 item 46 (pipeline #6539 on `3e9dad0` passed: backend-tests 210 passed with no credentials, frontend lint + build); the 1e build-log "Tests & checks" and the 6.3 row 1e now point to it | `1e: dev notes: CI pipeline #6539 passed` |
| 4 Nov 2026 | Part 1e fix: the cheat-sheet limitation "No unit tests for `pipelines.py` mapping" was still there (missed in `3e9dad0`); replaced by the narrower "a few `pipelines.py` paths have no unit test" row that matches 6.5 | `1e: dev notes: limitation row now matches the 1e tests` |
| 4 Nov 2026 | Part 2c: new build-log section "Part 2c: GPU and boot disk per step in the estimate" (placed after 2b; in `cad776e`), PRD checklist rows accelerator type/count and persistent disk size Partial → Done, limitation "Accelerators not read from jobs; disk size fixed; one region" narrowed to "One region". Then: test IDs C12–C14 (the functions were first named `test_c10_`…`test_c12_`, which clashed with C10/C11), test inventory C12–C14 and 210 → 213, fresh 2c outputs in 6.2 (213 passed, lint, :8001 checks). Fixed because the code changed: inventory rows P7, P8, P10 (pipelines) now describe `machine_spec_of` | `2c: dev notes`, `2c: test IDs and dev notes inventory` |
| 4 Nov 2026 | Part 2c CI follow-up: new 6.4 item 47 (pipeline #6545 on `7735d26` passed: backend-tests 213 passed, frontend lint 0 warnings / 0 errors + build OK). Fixed because the code changed: PRD checklist row "Machine type per task" now names `machine_spec_of`. Part 1c and 1e sections left as they are (they describe the code at that time) | `2c: CI result` |
| 6 Nov 2026 | Part 8a: new build-log section "Part 8a: Fixes from the 6 Nov audit" (decisions D1–D9, nine commits `0c7a203` … `bb5686b`, new tests, demo line, panel questions), placed after Part 7. Updated: header (6 Nov, 8a commits), connections map (BigQuery row), file map (rows Dockerfile, `.dockerignore`, `pipelines.py`, `costs.py`, `billing.py`, `model_files.py`, `models.py`, `custom_models.py`, `endpoints.py`, `App.jsx`), part-relations row 8a, test inventory (213 → 220; C15, B13, MF11, CA10, E14, P11 (pipelines); cost API pricing pinned), fresh 8a outputs in 6.2, 6.3 row 8a, 6.4 items 48 (Rohit's 6 Nov real checks) and 49 (his two pending checks), test gaps (billing row, 502 row, Part 6 row narrowed; new rows for the image contents and the chip), cheat sheet (How to run 6 and deliverable 7: 210 → 220 tests with the new per-module counts, which had also missed the 2c +3; limitations: mock-region row, company email in history, no company billing export, audit items left on purpose). No earlier build-log section was rewritten: the Part 7 and 4b texts describe the code at that time, and 8a lists what changed | `8a: dev notes` |
| 6 Nov 2026 | Part 8a cloud-check follow-up: 6.4 item 49 now records Rohit's results (image lists `server.py`; BigQuery dry run validated, 52872 bytes) and what they do not prove; Part 8a status, 6.3 row 8a, the two test-gap rows and the Method 2 panel answer updated; GitLab pipeline #6617 on `30e65c3` passed (2 jobs, 1 min 17 s) and the MOCK DATA chip was seen in the browser. No code changed | `8a: dev notes: cloud checks` |
| 6 Nov 2026 | Part 8a: 6.4 item 49 gained Rohit's in-container `build_context` check (the four files incl. `server.py`); no other section changed, no code changed | `8a: dev notes: in-container check` |
| 11 Nov 2026 | Docker run commands now publish the port on localhost only (`-p 127.0.0.1:8080:8080` instead of `-p 8080:8080`), because the portal has no login. Changed: Dockerfile comments, `README.md`, `DEPLOYMENT.md` section 6 (plus a note), the Part 7 demo script, cheat sheet How to run 16, and a new line in Security points. 6.4 items 42–43 left as they are (they record what was run on 4 Nov). Comments and docs only, no code changed | `8a: docker run commands bind to localhost` |
| 12 Nov 2026 | Part 9 (Rakesh's PoC feedback): new build-log section "Part 9" (decisions D1–D12, commits `d8d999a` … `37bbfbc`, data flow, `run_store.py` functions, real-data check, problems, demo lines, panel questions), placed after Part 8a. Updated: header (dates, Part 9 commits), section 1 module table, connections map (ASCII: `run_sync.py`, `run_store.py`, `runs.db`; table: list-runs and one-run rows rewritten because the code changed, new local-database row, mock row, pipeline script line), file map (109 files; 7 new rows; rows for `.gitignore`, `config.example.yaml`, `config.py`, `conftest.py`, `main.py`, `pipelines.py`, `costs.py`, `api.js`, `PipelineDashboard.jsx`, `CostAnalysis.jsx`, `sample_pipeline.py`, `DEV_NOTES.md`), dependency trees, section 5 (row 9), 6.1 (235 tests, RS1–RS7, SY1–SY8; the `conftest.py` bullet fixed because the file is no longer empty), 6.2 (fresh outputs at `37bbfbc`), 6.3 (row 9), 6.4 (item 50, Rohit's 30 runs, pending), 6.5 (two rows narrowed, four added), cheat sheet (How to run 6, 8, new 17; PRD checklist Module 1 rows now name the SQL functions, two Module 2 rows; Part 9 numbers; a security point; limitations: the "filtering in the browser" row replaced because it is no longer true, the literals row and the `sample_pipeline.py` size corrected, six rows added; walkthrough steps 3–4). Fixed because the code changed: Parts 1a and 1b got a "Changed in Part 9b" note | `9: dev notes` |
| 13 Nov 2026 | Part 9 follow-up: the Refresh filter changed from `>` to `>=` (`78cce68`) and CLAUDE.md's dates (`b4aa36e`: code freeze 15 Nov, panel demo 18 Nov); Rohit's 30 runs. Fixed because the code changed: connections map (list-runs row), file map (`test_run_sync.py` row), Part 9 D7, data flow, demo line and the same-moment panel question (answer rewritten), 6.1 (236 tests, SY2's filter, `FakeVertex`, new SY9), 6.5 (time-filter row). Updated: header, Part 9 status and a new "Follow-up on 13 Nov" block, 6.2 (fresh outputs at `b4aa36e`), 6.3 row 9, 6.4 item 50 (done: final names, batches, cost table; the 12 Nov planned names replaced), cheat sheet (How to run 6 and 8, Part 9 numbers), a panel question on the per-pipeline table. Earlier "16 Nov" mentions are dated records and were kept | `9b: dev notes: same-second fix and the 30 runs` |
| 13 Nov 2026 | Part 9d follow-up: `docs/COST_PROOF.md` filled in (`f0601f2`) with Rohit's prices from the Vertex AI pricing page (Mumbai, Training) and three screenshots in `docs/price-proof/`. Updated: file map (`COST_PROOF.md` row), Part 9 status, demo line, the "where are the prices from" panel answer | `9d: dev notes: cost proof filled in` |
| 13 Nov 2026 | Cheat sheet walkthrough step 9: stale current total "210 tests" → 236 (220 backend + 16 SDK, `pytest backend sdk`). Dated counts elsewhere kept as recorded | `9: dev notes: walkthrough test count` |
| 13 Nov 2026 | Part 9c follow-up: new test SY10 (`b258bf8`) checks the stored cost of the COST_PROOF run against Rohit's hand-worked value. Updated: file map (`test_run_sync.py` row), Part 9 status, "What each new test pins down" pointer, Tests & checks, 6.1 (237 tests, expected-values note, new SY10 row), 6.2 (fresh outputs at `b258bf8`), 6.3 row 9, cheat sheet (How to run 6, walkthrough step 9). Dated 236 counts kept as recorded | `9c: dev notes: SY10 test` |
| 14 Nov 2026 | Comments, test docstrings, `config.example.yaml` and `docs/COST_PROOF.md` now describe the code as one product: part numbers ("Part 9b", "1c", "4a chat" …) and the review reference removed (`e218a26`, 29 files, comments and docs only; 237 passed, lint clean, `/api/pipeline-runs` 35 runs and `/api/cost-per-pipeline` 7 pipelines on :8000). Quotes of the old comments in the file map and build logs are kept as history; part IDs in these notes are unchanged | `docs: dev notes: one-product wording` |
