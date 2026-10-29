# MLOps Portal for Vertex AI (Sigmoid tech demo)

Author: H Sai Rohit (DataOps intern). Deadline: 6 Nov 2026.
Requirements: H_Sai_Rohit.md (follow it strictly, no extra features).

## Coding rules
- I am a beginner: code must be simple and easy to explain in the demo.
- Plain functions, clear names, short comments explaining *why*. No clever tricks.
- One PRD module = one backend file + one frontend section file. If a section
  passes ~200 lines, move a display-only part (no data fetching or logic) into
  its own file in sections/, e.g. PipelineToolbar.jsx.
  Exception: a details dialog for one item (e.g. PipelineDetails.jsx) may load
  that item's own data; the section only remembers which item is selected. A
  small component used by two files (e.g. StatusChip.jsx) gets its own
  display-only file.
- Files under ~200 lines, functions under ~30 lines.
- Single-page dashboard: App.jsx swaps sections with React state. No router.
- Build in small pieces; each piece must run before the next one starts.
- Shared display helpers (times, durations, labels) live in frontend/src/format.js;
  import them instead of writing new ones. Only add a helper there when two or
  more sections need it.

## Stack
- Frontend: React + Vite, plain JavaScript, Material UI, Recharts, plain fetch.
- Backend: Python 3.11, FastAPI, Google Cloud client libraries, PyYAML, pytest.
- Auth: Application Default Credentials (no key files in the code).
- All project settings live in config.yaml (copy of config.example.yaml).
- Mock mode: `use_mock_data: true` returns backend/mock_data.json.

## GCP
- Real settings (project, region, bucket, service account, billing table) live
  only in config.yaml, which is git-ignored. Never write project IDs or
  credentials into committed files; no service account key files.
- Two gcloud profiles: `company` (main) and `trial` (backup). Switch with
  `gcloud config configurations activate <name>`. ADC is switched separately.
- Pipelines and endpoints run as the service account mlops-pipeline-sa.
- gcloud/bq commands and pipeline runs are run by me in my own terminal,
  not through Claude Code.
