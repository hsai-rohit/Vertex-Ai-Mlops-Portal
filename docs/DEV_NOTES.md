# Development notes: MLOps Portal for Vertex AI

These notes record what has been built, part by part, so the project can be studied
without walking through every commit. Everything here comes from the repo itself:
`git log`, `git show`, the current code, `H_Sai_Rohit.md` (the PRD) and `CLAUDE.md`.
Where neither a commit nor the code says *why* something was done, the text says
**(reason not recorded, confirm with Rohit)**.

Placeholders are used instead of real values: `<PROJECT_ID>`, `<BUCKET>` (=
`<PROJECT_ID>-mlops`), `<BILLING_TABLE>`. The real values live only in `config.yaml`,
which is git-ignored.

Covers parts **0a–2b**: 30 commits, from `0a17f36` to `423196c`.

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
  (Module 2).

A **mock mode** (`use_mock_data: true` in `config.yaml`) shows sample data from
`backend/mock_data.json` instead of calling Google Cloud.

### PRD modules: done and pending
| PRD module | State | Where |
|---|---|---|
| 1. Vertex AI Pipeline Dashboard | Done (execution graph, which the PRD marks optional, not built) | `backend/pipelines.py`, `sections/PipelineDashboard.jsx`, `PipelineToolbar.jsx`, `PipelineDetails.jsx` |
| 2. Pipeline Cost Analysis | Done, with partial points listed in the PRD checklist (section 6) | `backend/costs.py`, `backend/billing.py`, `sections/CostAnalysis.jsx` + 4 display files |
| 3. Production Logging SDK + viewer | Pending (placeholder section) | `sections/LogViewer.jsx` |
| 4. Model Registration | Pending (placeholder) | `sections/ModelRegistry.jsx` |
| 5. Model Deployment | Pending (placeholder) | `sections/ModelDeployment.jsx` |
| 6. Endpoint Management | Pending (placeholder) | `sections/EndpointManagement.jsx` |

### Tech stack: what each piece is for
"Why" uses what the PRD, `CLAUDE.md` or a code comment says. Where they say nothing
about why it beat other options, that is marked.

| Tool | What it does for us | Why chosen |
|---|---|---|
| React | Builds the page out of components (`App.jsx`, `sections/*.jsx`) | PRD: "Frontend: React (or equivalent SPA framework)". |
| Vite | Dev server and build tool (`npm run dev`, `vite build`) | Its dev proxy sends `/api` to FastAPI, so "the browser only talks to one server and we don't need CORS" (`vite.config.js`). Why Vite over other build tools: (reason not recorded, confirm with Rohit). |
| Material UI (MUI) | Ready-made table, dialog, chip, card, drawer, text field and button components; `CssBaseline` resets browser styles | Listed in `CLAUDE.md` Stack. Why MUI over other UI libraries: (reason not recorded, confirm with Rohit). |
| Recharts | Daily / monthly bar charts in `CostTrends.jsx` (added in `423196c`) | Listed in `CLAUDE.md` Stack from 0a. Why Recharts over other chart libraries: (reason not recorded, confirm with Rohit). |
| FastAPI | Backend web framework; each route is a plain Python function | PRD: "Backend: Python (FastAPI preferred)". |
| uvicorn | Runs the FastAPI app on port 8000 | `backend/requirements.txt` comment. |
| Google Cloud client libraries | `google-cloud-aiplatform` (Vertex AI), `google-cloud-bigquery` (billing export); `-logging` and `-storage` are installed for Modules 3 and 4 | "One library per service we call" (`backend/requirements.txt`). |
| PyYAML | Reads `config.yaml` (`yaml.safe_load`) | All settings live in `config.yaml` (`CLAUDE.md`). |
| pytest + httpx | Unit tests and mock-mode API tests (`TestClient` needs httpx) | `CLAUDE.md` Stack; httpx comment in `backend/requirements.txt`. |
| oxlint | Lints the frontend (`npm --prefix frontend run lint`) | (reason not recorded, confirm with Rohit) |
| Application Default Credentials (ADC) | Google libraries find the login automatically; no key file in code | PRD: "Authentication: Google Cloud IAM / Application Default Credentials"; `CLAUDE.md`: "no key files in the code". |

### Alternatives we did not use
| Not used | Used instead | Why (from the repo) |
|---|---|---|
| React Router | `App.jsx` keeps `selectedSection` in React state and shows that section | `CLAUDE.md`: "Single-page dashboard: App.jsx swaps sections with React state. No router." PRD: navigate "without leaving the page". |
| axios | Plain `fetch` in `api.js`, with our own `response.ok` check | `CLAUDE.md` Stack says "plain fetch"; `api.js` comment: fetch does not fail on HTTP errors, so we check ourselves. Why not axios beyond that: (reason not recorded, confirm with Rohit). |
| Always calling GCP | Mock mode (`use_mock_data`) | "So the demo works without calling GCP" (`pipelines.py`); tests run "No Google Cloud calls" (`test_costs_api.py`). |
| CORS middleware in FastAPI | Vite proxy | `main.py`: "No CORS setup needed: the Vite dev server proxies /api to port 8000." |
| Service account key files | ADC | `CLAUDE.md`; `.gitignore` also blocks `*-key.json`. |
| A backend route for CSV | Browser builds the file (`csv.js`) | "so no backend route is needed" (`csv.js`). |
| Filtering on the server | Filtering in the browser | Commit `1b7f75e` says "filtered in the browser". Why: (reason not recorded, confirm with Rohit). |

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
                         │  ├─ costs.py ───── /api/costs/{job_id}       │
                         │  │   │             /api/cost-trends          │
                         │  │   └─ billing.py (maths + BigQuery query)  │
                         │  └─ config.py ◄── config.yaml (git-ignored)  │
                         │                ◄── mock_data.json (mock mode)│
                         └──────┬─────────────────────┬─────────────────┘
                     ADC        │ aiplatform SDK      │ bigquery SDK
                                ▼                     ▼
                    Vertex AI Pipelines       BigQuery billing export
                    (PipelineJob, CustomJob)  <BILLING_TABLE>

   Browser ── "View logs" / "Open run logs" link (new tab) ──► Cloud Logging Console
             (the URL is built by pipelines.py logging_url())

   Laptop terminal (Rohit runs these, not Claude Code):
     pipelines/sample_pipeline.py ── aiplatform SDK (ADC) ──► Vertex AI Pipelines
         pipeline_root gs://<BUCKET>/pipeline-root, runs as mlops-pipeline-sa
         save_model step ──► gs://<BUCKET>/models/sample-model/model.pkl
     setup.sh <PROJECT_ID> ── gcloud ──► APIs, bucket, Artifact Registry, service account, IAM roles
```

| From → To | How | Auth used | config.yaml key | File where it lives | Mock mode |
|---|---|---|---|---|---|
| Browser → Vite dev server | `fetch('/api/...')` in `getJson()` | none (local) | none | `frontend/src/api.js` | same |
| Vite → FastAPI | Dev proxy `'/api': 'http://localhost:8000'` | none (local) | none | `frontend/vite.config.js` | same |
| config.yaml → every backend file | `load_config()` runs once at import; others do `from config import settings` | none | all keys | `backend/config.py` | `use_mock_data: true` switches the routes below to mock data |
| mock_data.json → routes | `load_mock_data(section)` reads one section: `pipelines`, `pipeline_details`, `billing_rows` | none | `use_mock_data` | `backend/config.py`, called from `pipelines.py`, `costs.py` | this *is* mock mode |
| FastAPI → Vertex AI (list runs) | `aiplatform.PipelineJob.list(order_by="create_time desc")` | ADC of whoever runs uvicorn | `project_id`, `region` (`aiplatform.init`) | `backend/pipelines.py` `list_pipelines()` | returns `mock_data.json` → `pipelines` |
| FastAPI → Vertex AI (one run) | `aiplatform.PipelineJob.get(job_id)` then `aiplatform.CustomJob.get(...)` per step for the machine type | ADC | `project_id`, `region` | `pipelines.py` `get_pipeline_details()`, `machine_type_of()` | returns `pipeline_details[job_id]`, or 404 |
| FastAPI → pricing table | `settings["pricing"]` passed into `estimate_run_cost()` | none | `pricing` | `backend/costs.py` | same pricing, mock tasks |
| FastAPI → BigQuery billing export | `bigquery.Client(project=...)`, parameterised query, `_PARTITIONTIME` window, `maximum_bytes_billed=100_000_000` | ADC | `project_id`, `billing_table` | `backend/billing.py` `query_billing_rows()`, called from `costs.py` `load_billing_rows()` / `load_all_billing_rows()` | rows from `billing_rows` (no date window); no BigQuery call |
| UI → Cloud Logging | Plain link, opens Console in a new tab; filter + time range in the URL | the user's own browser login to the Console | `project_id` (in `?project=`) | URL built in `pipelines.py` `logging_url()`; shown in `PipelineDetails.jsx` | links point to a fake `demo-project` |
| Pipeline script → Vertex AI + GCS | `aiplatform.PipelineJob(...).submit(service_account=...)`; outputs under `pipeline_root` | ADC on the laptop to submit; the run itself runs as `mlops-pipeline-sa` | `project_id`, `region`, `bucket`, `pipeline_service_account` | `pipelines/sample_pipeline.py` `submit_pipeline()` | not used (always real; costs money) |
| setup.sh → gcloud / IAM / APIs | `gcloud services enable`, `gcloud storage buckets create`, `gcloud artifacts repositories create`, `gcloud iam service-accounts create`, `add-iam-policy-binding` | the active gcloud profile (owner-level rights needed) | none: project ID is the first argument | `setup.sh` | not used |

---

## 3. File map

One row per file in `git ls-files` (except `frontend/package-lock.json`): 41 files.
"Created in" is the commit that added the file; later commits that changed it are in
brackets.

| File | What it does | Why it was created (why a separate file) | Created in | Imports / calls | Is used by |
|---|---|---|---|---|---|
| `.gitignore` | Keeps secrets, venv, node_modules, build output, model files and editor files out of Git | Repo-wide ignore list; `config.yaml` is listed first because it holds real values | `0a17f36` (`81b87e9`) | none | Git |
| `CLAUDE.md` | Project rules: coding rules, stack, GCP rules, workflow | Rules the AI pair programmer reads at the start of each session (reason for the file name: Claude Code reads `CLAUDE.md` automatically) | `0a17f36` (`8321aee`, `eafa0df`, `9a655e3`, `3c2b7fa`, `81b87e9`) | none | Claude Code sessions, Rohit |
| `H_Sai_Rohit.md` | The problem statement (PRD) | Kept in the repo so it can be followed "strictly" (`CLAUDE.md`) | `0a17f36` | none | `CLAUDE.md` points to it |
| `config.example.yaml` | Safe template of all settings, with placeholder values and the pricing table | Committed copy; real values go in git-ignored `config.yaml` (its header comment) | `0a17f36` (`5faf9b1`) | none | Copied to `config.yaml`; `test_costs.py` copies its pricing block |
| `setup.sh` | One-time GCP setup: APIs, bucket, Artifact Registry, service account, IAM roles | Infrastructure as a re-runnable script ("Safe to run again: it skips anything that already exists") | `0a17f36` (`8321aee`, `c316eb3`) | `gcloud` | Rohit, by hand |
| `backend/config.py` | Loads `config.yaml` into `settings`; `load_mock_data()` | One place for settings; mock loader "lives here, next to the settings, because every module (2-6) will reuse it" | `8245e94` (`bb4e62a`) | `yaml`, `json`, `pathlib` | `main.py`, `pipelines.py`, `costs.py`, `test_costs_api.py` |
| `backend/main.py` | Creates the FastAPI app, includes routers, `/api/health`, hides the FutureWarning | App entry point; module routers are added here | `8245e94` (`bb4e62a`, `6782bf3`) | `config`, `pipelines`, `costs`, `fastapi` | uvicorn (`main:app`), `test_costs_api.py` |
| `backend/requirements.txt` | Backend Python packages | One install list for the backend venv | `8245e94` (`6782bf3`) | none | `uv pip install -r` |
| `backend/pipelines.py` | Module 1 routes: list runs, one run's details; job → dict mapping; Cloud Logging URLs | "One PRD module = one backend file" (`CLAUDE.md`) | `bb4e62a` (`2a77b69`, `6782bf3`, `cad4326`) | `config`, `aiplatform`, `fastapi` | `main.py`, `costs.py` (calls `get_pipeline_details`) |
| `backend/mock_data.json` | Sample runs, run details and billing rows for mock mode | Data, not code; read by `load_mock_data()` | `bb4e62a` (`2a77b69`, `6782bf3`, `cad4326`) | none | `config.load_mock_data()` |
| `backend/costs.py` | Module 2: estimate maths (Approach 2), compare, the two cost routes | Module 2's backend file; estimate functions take `pricing` as an argument "so the tests can use fixed agreed prices" | `5faf9b1` (`6782bf3`, `abeb3d8`, `cad4326`, `f6e1a3d`, `1cf1701`) | `billing`, `config`, `pipelines`, `fastapi` | `main.py`, `test_costs.py`, `test_costs_api.py` |
| `backend/billing.py` | Module 2 Approach 1: SKU categories, INR→USD per row, per-task allocation, trends, partition windows, the BigQuery query | Kept apart from `costs.py` so "the plain functions ... do the maths, so pytest can check them without Google" (docstring); also keeps `costs.py` near 200 lines (reason for the split beyond the docstring: not recorded, confirm with Rohit) | `656718a` (`cad4326`) | `google.cloud.bigquery`, `datetime` | `costs.py`, `test_billing.py` |
| `backend/conftest.py` | Empty file | "its presence makes pytest put backend/ on the import path, so tests can 'import costs'" | `5faf9b1` | none | pytest |
| `backend/tests/test_costs.py` | 11 unit tests for the estimate maths and `compare_costs` | Hand-checked expected values, agreed 29 Oct | `5faf9b1` (`1cf1701`) | `costs` | pytest |
| `backend/tests/test_costs_api.py` | 14 mock-mode API tests for `/api/costs/{job_id}`, `/api/cost-trends`, `/api/pipelines/{job_id}` | API tests with `TestClient`, no Google calls (workflow rule in `CLAUDE.md` / 0e) | `6782bf3` (`abeb3d8`, `cad4326`, `f6e1a3d`, `1cf1701`) | `main.app`, `costs`, `config.settings` | pytest |
| `backend/tests/test_billing.py` | 12 unit tests for `billing.py` | Hand-checked values; round rate 88 INR/USD so sums are easy | `656718a` | `billing` | pytest |
| `frontend/.gitignore` | Ignores node_modules, dist, logs inside `frontend/` | Came with the Vite project (reason not recorded, confirm with Rohit) | `be5656f` | none | Git |
| `frontend/.oxlintrc.json` | oxlint rules (React hooks rules, `only-export-components`) | Lint settings for `npm run lint` | `be5656f` | none | oxlint |
| `frontend/index.html` | The one HTML page; loads `/src/main.jsx` | Vite's entry page (single-page app) | `be5656f` | `main.jsx` | browser, Vite |
| `frontend/package.json` | npm packages and scripts (`dev`, `build`, `lint`) | Frontend dependency list | `be5656f` (`423196c` added recharts) | none | npm |
| `frontend/vite.config.js` | React plugin + `/api` proxy to port 8000 | Proxy avoids CORS | `be5656f` | `@vitejs/plugin-react` | Vite |
| `frontend/src/main.jsx` | Mounts `<App />` with `CssBaseline` in `StrictMode` | React entry point | `be5656f` | `App.jsx`, MUI | `index.html` |
| `frontend/src/App.jsx` | Top bar (project + region from `/api/health`), side menu, swaps sections | The single page; menu and main area built from one `SECTIONS` list | `be5656f` (`9d6a886`) | `api.js` (`getHealth`), all 6 section files, MUI | `main.jsx` |
| `frontend/src/api.js` | Every backend call: `getJson`, `getHealth`, `getPipelines`, `getPipelineDetails`, `getRunCost`, `getCostTrends` | "All calls to the backend live in this file" | `be5656f` (`9d6a886`, `0e5ea06`, `abeb3d8`, `423196c`) | `fetch` | `App.jsx`, `PipelineDashboard.jsx`, `PipelineDetails.jsx`, `CostAnalysis.jsx` |
| `frontend/src/format.js` | `formatTime`, `formatDuration`, `formatLabels` | Shared display helpers "for reuse across sections" (`eafa0df`, `CLAUDE.md` rule) | `eafa0df` | none | `PipelineDashboard.jsx`, `PipelineDetails.jsx`, `CostBreakdown.jsx`, `ActualCostCards.jsx` |
| `frontend/src/csv.js` | `toCsv`, `downloadCsv` (browser download) | "shared by the per-step cost table and the daily cost trend" | `423196c` | `Blob`, `URL` | `CostBreakdown.jsx`, `CostTrends.jsx` |
| `frontend/src/sections/PipelineDashboard.jsx` | Module 1 section: loads runs, filter / sort state, table, opens details | Module 1's one section file | `be5656f` placeholder (`9d6a886`, `eafa0df`, `d5fb78a`, `1b7f75e`, `9a655e3`, `93c2f1b`, `cf4a4b0`, `0e5ea06`, `0f8c259`) | `api.js`, `format.js`, `PipelineToolbar`, `PipelineDetails`, `StatusChip` | `App.jsx` |
| `frontend/src/sections/PipelineToolbar.jsx` | Search box, status filter, date filters, sort toggle, Refresh button | Display-only part moved out when the section grew (`9a655e3`, `CLAUDE.md` ~200-line rule) | `9a655e3` (`93c2f1b`, `cf4a4b0`) | MUI | `PipelineDashboard.jsx` |
| `frontend/src/sections/StatusChip.jsx` | Coloured chip for a status | "Shared by the runs table and the pipeline details dialog" | `0e5ea06` | MUI `Chip` | `PipelineDashboard.jsx`, `PipelineDetails.jsx` |
| `frontend/src/sections/PipelineDetails.jsx` | Details dialog for one run: logs button, parameters table, tasks table | "Loads its own run's details, so the dashboard only has to remember which run is open" (`CLAUDE.md` exception added in `3c2b7fa`) | `0f8c259` (`3c2b7fa`) | `api.js` (`getPipelineDetails`), `format.js`, `StatusChip` | `PipelineDashboard.jsx` |
| `frontend/src/sections/CostAnalysis.jsx` | Module 2 section: run picker, loads cost and trends, `formatCost` | Module 2's one section file | `be5656f` placeholder (`abeb3d8`, `1cf1701`, `423196c`) | `api.js`, `CostBreakdown`, `CostTrends` | `App.jsx` |
| `frontend/src/sections/CostBreakdown.jsx` | Estimated cost cards, per-step table (estimated + allocated actual), CSV export | Display-only part of Module 2 ("No fetching or state") | `abeb3d8` (`1cf1701`, `423196c`) | `csv.js`, `format.js`, `ActualCostCards`, `SummaryCard` | `CostAnalysis.jsx` |
| `frontend/src/sections/ActualCostCards.jsx` | Exact-cost cards (Approach 1), difference, % error | Display-only; split out in `1cf1701` (reason for the split: keeps `CostBreakdown.jsx` under ~200 lines per the `CLAUDE.md` rule; not stated in the commit, confirm with Rohit) | `1cf1701` | `format.js`, `SummaryCard` | `CostBreakdown.jsx` |
| `frontend/src/sections/SummaryCard.jsx` | `SummaryCard` and `CardRow` | "Shared by CostBreakdown and ActualCostCards" | `1cf1701` | MUI | `CostBreakdown.jsx`, `ActualCostCards.jsx` |
| `frontend/src/sections/CostTrends.jsx` | Daily / monthly bar charts, cost per pipeline table, daily CSV export | Display-only; "CostAnalysis loads the trends once and passes them in" | `423196c` | `recharts`, `csv.js`, MUI | `CostAnalysis.jsx` |
| `frontend/src/sections/LogViewer.jsx` | Placeholder ("Coming soon") | One section per PRD module, created up front in 0b | `be5656f` | MUI | `App.jsx` |
| `frontend/src/sections/ModelRegistry.jsx` | Placeholder | same | `be5656f` | MUI | `App.jsx` |
| `frontend/src/sections/ModelDeployment.jsx` | Placeholder | same | `be5656f` | MUI | `App.jsx` |
| `frontend/src/sections/EndpointManagement.jsx` | Placeholder | same | `be5656f` | MUI | `App.jsx` |
| `pipelines/requirements.txt` | Packages for the sample pipeline (kfp, scikit-learn 1.5.2, aiplatform, pyyaml) | "listed so this folder works on its own" | `309cbd4` (`0c15488`) | none | `uv pip install -r` |
| `pipelines/sample_pipeline.py` | 3-step KFP pipeline (load → train → save) and the script that compiles and submits it | Gives the dashboard real runs, including a failed one ("so the dashboard has a failed run to show") | `7909b05` (`0c15488`, `3a74161`) | `kfp`, `aiplatform`, `yaml` | Rohit, by hand |

### Backend dependency tree
```
main.py
├── config.py  (settings, load_mock_data)  ◄── config.yaml, mock_data.json
├── pipelines.py ──► config.py, google.cloud.aiplatform
└── costs.py
    ├── config.py
    ├── pipelines.py   (get_pipeline_details, reused as a plain function)
    └── billing.py ──► google.cloud.bigquery   (no config import: gets values as arguments)

tests/test_costs.py     ──► costs.py
tests/test_billing.py   ──► billing.py
tests/test_costs_api.py ──► main.app, costs.py, config.settings
```

### Frontend dependency tree
```
index.html → main.jsx → App.jsx ──► api.js (getHealth)
  ├── PipelineDashboard.jsx ──► api.js (getPipelines), format.js
  │     ├── PipelineToolbar.jsx
  │     ├── StatusChip.jsx
  │     └── PipelineDetails.jsx ──► api.js (getPipelineDetails), format.js, StatusChip.jsx
  ├── CostAnalysis.jsx ──► api.js (getPipelines, getRunCost, getCostTrends)
  │     ├── CostBreakdown.jsx ──► csv.js, format.js, SummaryCard.jsx
  │     │     └── ActualCostCards.jsx ──► format.js, SummaryCard.jsx
  │     └── CostTrends.jsx ──► recharts, csv.js
  ├── LogViewer.jsx          (placeholder)
  ├── ModelRegistry.jsx      (placeholder)
  ├── ModelDeployment.jsx    (placeholder)
  └── EndpointManagement.jsx (placeholder)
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

**Tests & checks.** None in this part (tests start in 2a).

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

**Tests & checks.** No tests yet. Check: `curl -s http://localhost:8000/api/health`.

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

**Tests & checks.** No automated tests. Checked by running it (Rohit runs pipeline runs
himself, `CLAUDE.md`).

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

**Tests & checks.** None automated.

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
from the code", so tests check what the code *should* do. Other reasons:
(reason not recorded in the repo, confirm with Rohit).

**Commits.**
| Hash | Message | Files touched | What changed | Why its own step |
|---|---|---|---|---|
| `81b87e9` | 0e: add workflow rules (tests, commits, terminal) to CLAUDE.md | `.gitignore`, `CLAUDE.md` | Workflow section; ignore personal settings file | Process change, not module code |

**Files created or changed.** `CLAUDE.md`, `.gitignore`.

**Data flow.** Not applicable.

**Key functions.** None.

**Tests & checks.** Defines the checks used from 2a on.

**Problems we hit & fixes.** (none recorded in the commit)

**Link to other parts.** Every 2a/2b commit follows these rules (tests with hand-checked
values, part prefixes).

**Demo script.** Show the Workflow section of `CLAUDE.md`.

**Be ready to answer.**
- *Did you use AI?* Yes, Claude as a pair programmer; the rules in `CLAUDE.md` limit what it may run and every commit carries a Co-Authored-By line.
- *How do you know the tests are right?* Expected values were worked out by hand and agreed before the tests were written.
- *Who runs cloud commands?* Rohit, in his own terminal; Claude Code never runs gcloud, bq or gsutil.

---

### Part 1a: Pipeline list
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

**Tests & checks.** No automated tests for `job_to_dict` yet (see Known limitations).
Check: `curl -s http://localhost:8000/api/pipelines` returns 3 runs in mock mode.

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

**Tests & checks.** Lint; browser checks (frontend has no unit tests).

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
- *Why filter in the browser?* The full list is already loaded; filtering it again on each keystroke needs no extra request. (Why not server-side beyond that: reason not recorded, confirm with Rohit.)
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
- The execution graph (optional in the PRD) was not built: (reason not recorded, confirm
  with Rohit).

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

**Tests & checks.** `test_pipeline_details_now_include_status` (added in 2a) and
`test_unknown_run_is_404` (via the cost route) cover the details route in mock mode.
Check: `curl -s http://localhost:8000/api/pipelines/demo-training-pipeline-20261021170000`.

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
`create_time` to this response.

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
| `formatCost` | `CostAnalysis.jsx` | 4 decimals, currency symbol, optional sign |
| `RunPicker`, `CostContent` | same | Run dropdown; spinner / error / empty / cost |
| `CostBreakdown`, `TaskCostTable` | `CostBreakdown.jsx` | Cards and per-step table |

**Tests & checks.** `test_costs.py` (11 tests) and the 2a part of `test_costs_api.py`.
Hand-checked pricing inputs (`TEST_PRICING`, same as `config.example.yaml`):
- e2-highmem-2: 2 × $0.0301 + 16 × $0.00404 = **$0.12484 / h**
- default disk: 100 GB × $0.000321 = **$0.0321 / h** → step total **$0.15694 / h**
- 1 h e2-highmem-2 (t1): compute 0.12484, storage 0.0321, total 0.15694
- 30 min (t2): 0.06242 + 0.01605 = 0.07847
- n1-standard-4 + 1 × T4, 1 h (t3): 0.26215 + 0.4715 + 0.0321 = 0.76575
- never ran (t4): all 0, `price_known` True; unknown machine (t5): compute 0, storage 0.0321, `price_known` False
- run fee $0.03 once per run
- mock SUCCEEDED run (142 + 195 + 75 = 412 s): 0.15694 × 412 / 3600 + 0.03 = **$0.04796091**, High
- mock FAILED run (132 + 82 s, save-model never ran): **$0.03932921**, High
- mock RUNNING run: **$0.04259879**, Medium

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

**Tests & checks.** `test_billing.py` (12) and the 2b part of `test_costs_api.py`.
Hand-checked values:
- SKU categories (t1): fee, core, RAM → compute; SSD PD → storage; T4 GPU → accelerator; inter-zone egress → network.
- INR→USD per row (t5): 88 INR at 88 + 270 INR at 90 = 1 + 3 = **$4.00** (an average rate of 89 would give 4.0225).
- Mock SUCCEEDED run (rows copied from a real trial run, rate 95.98875 INR/USD): fee 2.879663 + core 0.250645 + RAM 0.268693 + disk 0.131159 = **₹3.530160** → compute ₹3.399001, storage ₹0.131159 → **$0.03677681**.
- Comparison: 0.04796091 − 0.03677681 = **+$0.01118410**, % error = 0.0111841 / 0.0367768 × 100 = **+30.41%**.
- Per-task allocation: non-fee cost 3.530160 − 2.879663 = ₹0.650497, split 142 : 195 : 75 → **₹0.224200, ₹0.307881, ₹0.118416**; Run level row = fee **₹2.879663** (≈ $0.0300).
- Allocation with all estimates 0 (t7): everything (₹8.88) at Run level.
- Mock FAILED run: allocation ₹0.339511, ₹0.210909, ₹0 (never ran), Run level ₹2.879662; % error +10.06%.
- Trends (mock): 4 days, months 2026-09 ₹7.072826 and 2026-10 ₹6.960242; per pipeline: demo-training, 4 runs, ₹14.033068.
- UTC days (t9): 2026-10-31T20:00Z is 1 Nov in IST but counts in October.
- Partition windows (t11): created 2026-10-27 → read 2026-10-26 to 2026-11-01 (exclusive); trends on 2026-10-29 → 2026-08-01 to 2026-10-30.
- Error handling: billing error keeps the estimate (200 + `actual_error`); trends error is 502; no billing table → `billing_export_configured: false`, empty lists.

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
(Module 5 deployment cost) needs it".

**Demo script.** Cost Analysis → SUCCEEDED run: Estimated cards, Exact cost cards (₹ and ≈ $,
credits), Difference +$0.0112, % error +30.41%, per-step table with Run level row, Export
CSV; scroll to the trends charts and per-pipeline table; Export CSV.
`curl -s http://localhost:8000/api/cost-trends`.

**Be ready to answer.**
- *How do you find a run's billing rows?* Vertex AI adds the label `vertex-ai-pipelines-run-billing-id` to billing rows; we match it with the run's `run_id`.
- *How do you keep BigQuery costs low?* `_PARTITIONTIME` limits the days read, and `maximum_bytes_billed = 100 MB` makes BigQuery refuse anything bigger (worst case about $0.0006).
- *How is cost per task possible if billing has no task names?* It's an allocation: the run's non-fee cost is split by each step's share of the estimate; the fee stays at Run level. The screen says so.
- *Why compare in USD?* The estimate is in USD; each billing row is converted with its own day's rate.
- *Why is the estimate 30% higher than actual?* The fee matches almost exactly ($0.0300 vs $0.03); the gap is machine time: estimated $0.0180 vs billed $0.0068 for that run. (Why the gap exists: reason not recorded, confirm with Rohit.)

---

## 5. How the parts relate

| Part | Depends on | Reused by |
|---|---|---|
| 0a Project setup | – | everything (`config.yaml` template, `.gitignore`, `setup.sh`, rules) |
| 0b Skeleton | 0a (`config.yaml`) | every module: `config.py`, `main.py` routers, `api.js`, `App.jsx` sections |
| 0c Sample pipeline | 0a (bucket, service account) | 1a–1c (real runs to show), 2a (machine type `e2-highmem-2`, real runtimes in tests), Module 4 later (`model.pkl`) |
| 0d setup.sh fixes | 0a | security story; safe pushing |
| 0e Workflow | – | 2a, 2b (tests, commit rules) |
| 1a Pipeline list | 0b | 1b (filter/sort), 1c (`job_id` click), 2a/2b (run picker, `run_id`) |
| 1b Toolbar | 1a | `format.js` reused by 1c, 2b; display-only file rule reused by Module 2 files |
| 1c Details | 1a, 1b (`format.js`) | 2a (steps, machine types, runtimes, status via `get_pipeline_details`), 2b (`run_id`, `create_time`) |
| 2a Estimated cost | 1c | 2b (estimate kept on billing errors, per-step shares for allocation, difference / % error) |
| 2b Exact cost | 1a, 1c, 2a | Module 5 later (`formatCost`, per the code comment) |

---

## 6. Tech demo cheat sheet

### How to run
1. One-time GCP setup (owner-level rights): `gcloud config configurations activate <profile>` then `bash setup.sh <PROJECT_ID>`.
2. `cp config.example.yaml config.yaml` and fill in real values (or set `use_mock_data: true`).
3. ADC login (Rohit runs this): `gcloud auth application-default login`.
4. Backend: create `.venv`, `uv pip install -r backend/requirements.txt`, then from `backend/`: `uvicorn main:app --port 8000` (exact start command: (not recorded in the repo, confirm with Rohit)).
5. Tests: `.venv/bin/pytest backend -q` (37 tests, all mock / pure, no Google calls).
6. Frontend: `npm --prefix frontend install`, then `npm run dev` inside `frontend/` → `http://localhost:5173`. Lint: `npm --prefix frontend run lint`.
7. Mock vs real: `use_mock_data: true` → `mock_data.json`, no Google calls, works offline; `false` → Vertex AI and BigQuery via ADC.
8. Sample pipeline (costs money, Rohit runs): `.venv/bin/python pipelines/sample_pipeline.py [--fail]`.

### PRD coverage checklist
**Module 1: Pipeline Dashboard**
| PRD bullet | State | File |
|---|---|---|
| Display all pipeline runs | Done | `pipelines.py` `list_pipelines`, `PipelineDashboard.jsx` |
| 14 fields (name … project ID) | Done | `job_to_dict`, `COLUMNS` |
| Trigger Type (Manual / Scheduled / API) | Done (API needs our `trigger: api` label) | `work_out_trigger_type` |
| Search by pipeline name | Done | `filterRuns` |
| Filter by status | Done | `filterRuns`, `PipelineToolbar.jsx` |
| Filter by creation date | Done | `filterRuns` |
| Refresh button | Done | `handleRefresh` |
| Sort by latest execution | Done (by creation time) | `sortRuns` |
| Execution graph (optional) | Pending | – |
| Task names, task status | Done | `task_to_dict`, `PipelineDetails.jsx` |
| Machine type per task | Done | `machine_type_of` |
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
| Accelerator type and count | Partial: maths done and tested (t3); `pipelines.py` does not yet read accelerators from the custom job | `accelerator_cost_per_hour` |
| Execution duration | Done | `estimate_task_cost` |
| Persistent disk size | Partial: fixed default disk (100 GB pd-ssd) from config, not read per job | `storage_cost_per_hour` |
| Region pricing | Partial: one region's prices (asia-south1) in config | `config.example.yaml` |
| Configurable pricing tables | Done | `pricing` in `config.yaml` |
| Estimated / compute / accelerator / storage cost, confidence | Done | `estimate_run_cost`, `CostBreakdown.jsx` |
| Actual, Estimated, Difference, % Error | Done | `compare_costs`, `ActualCostCards.jsx` |

**Modules 3–6:** every bullet Pending (placeholder sections only).

**Deliverables:** 1 Source code: Partial (Modules 1–2). 2 Logging SDK: Pending. 3 Infra /
config docs: Partial (`setup.sh`, `config.example.yaml`, these notes). 4 Deployment
instructions: Pending. 5 README: Pending (no README yet). 6 Sample config: Done
(`config.example.yaml`). 7 Unit tests: Partial (37 tests for Module 2; none yet for
Module 1 mapping).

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

### Security points
- ADC everywhere: no service account key files; `.gitignore` blocks `*-key.json` and `.env`.
- `config.yaml` (project, bucket, service account, billing table) is git-ignored; only `config.example.yaml` with placeholders is committed. `setup.sh` takes the project ID as an argument.
- Pipelines run as `mlops-pipeline-sa` with least privilege: `aiplatform.user`, `logging.logWriter`, `artifactregistry.reader` on the project; `storage.objectAdmin` only on our bucket.
- BigQuery query uses parameters (no SQL injection); the table name comes only from `config.yaml`.
- `.claude/settings.local.json` (personal permissions) is git-ignored.
- Claude Code never runs gcloud / bq / gsutil or anything that costs money (`CLAUDE.md`).

### Known limitations (with an honest answer)
| Limitation | Honest answer |
|---|---|
| No execution graph | Optional in the PRD; tasks table covers task names, status, machine type and runtime. |
| Per-task actual cost is allocated, not measured | Billing rows have no step name; the screen says the cost is shared by estimated share. |
| Estimate is +30% above actual on the sample run | The fee matches; machine time is over-estimated. Pricing table is list price and static. |
| Accelerators not read from jobs; disk size fixed; one region | The maths supports GPUs (tested); reading them from the custom job is not done yet. |
| API trigger type depends on our own `trigger: api` label | Vertex AI only records schedules; nothing else marks API runs. |
| One `CustomJob.get` per step in details | Fine for 3-step pipelines; would be slow for very large pipelines. |
| `PipelineJob.list` returns all runs, filtering in the browser | Fine for a demo project with few runs; no paging yet. |
| No unit tests for `pipelines.py` mapping (`job_to_dict` etc.) | Module 2 has 37 tests; Module 1 tests still to add. |
| Billing export lags up to a day | Screen shows "No billing rows for this run yet" instead of an error. |
| No README, deployment guide or CI yet | Planned deliverables; not built in 0a–2b. |
| Portal has no login of its own | Runs locally; it acts with the ADC of whoever starts the backend. |
| Mock data region differs from the real region | Mock data is invented (`demo-project`); only billing amounts come from a real export. |
| The first commit `0a17f36` contains the trial project ID | Removed from all current files in `8321aee`; it is still in Git history. It's an ID, not a credential. |

### 2-minute walkthrough script
1. **Problem (15 s):** MLOps engineers jump between Console pages to see pipeline runs and what they cost. This portal puts runs, details, logs links and costs on one page.
2. **Architecture (20 s):** React + Vite in the browser; Vite proxies `/api` to FastAPI; FastAPI talks to Vertex AI and BigQuery with Application Default Credentials; all settings in a git-ignored `config.yaml`; mock mode for offline demos and tests.
3. **Pipeline Dashboard (30 s):** all 14 PRD columns; search, status and date filters, sort, refresh. Click the failed run: parameters, steps with machine type and runtime, the step that never ran, and a link straight to its logs in Cloud Logging.
4. **Cost Analysis (40 s):** the estimate from a configurable pricing table, with confidence; the exact cost from the billing export in INR and USD; difference and % error; per-step cost with the run fee on its own row; daily / monthly trends; CSV export.
5. **Production-minded points (15 s):** least-privilege service account, no key files, BigQuery partition filter and 100 MB cap, parameterised SQL, clear 404 / 502 errors, billing problems never hide the estimate, 37 tests with hand-checked values.

---

## 7. Notes changelog
| Date | Part added | Commit of the notes update |
|---|---|---|
| 30 Oct 2026 | First version: 0a, 0b, 0c, 0d, 0e, 1a, 1b, 1c, 2a, 2b | the `0f:` commit (`git log --oneline --grep="^0f:"`) |
