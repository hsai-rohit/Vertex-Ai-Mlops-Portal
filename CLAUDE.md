# MLOps Portal for Vertex AI (Sigmoid tech demo)

Author: H Sai Rohit (DataOps intern). Deadline: 6 Nov 2026.
Requirements: H_Sai_Rohit.md (follow it strictly, no extra features).

## Coding rules
- I am a beginner: code must be simple and easy to explain in the demo.
- Plain functions, clear names, short comments explaining *why*. No clever tricks.
- One PRD module = one backend file + one frontend section file.
- Files under ~200 lines, functions under ~30 lines.
- Single-page dashboard: App.jsx swaps sections with React state. No router.
- Build in small pieces; each piece must run before the next one starts.

## Stack
- Frontend: React + Vite, plain JavaScript, Material UI, Recharts, plain fetch.
- Backend: Python 3.11, FastAPI, Google Cloud client libraries, PyYAML, pytest.
- Auth: Application Default Credentials (no key files in the code).
- All project settings live in config.yaml (copy of config.example.yaml).
- Mock mode: `use_mock_data: true` returns backend/mock_data.json.

## GCP (free trial)
- Project: project-fb1b6084-f1bf-4864-bbe, region asia-south1
- Pipelines and endpoints run as the service account mlops-pipeline-sa.
