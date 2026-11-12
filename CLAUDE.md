# MLOps Portal for Vertex AI (Sigmoid tech demo)

Author: H Sai Rohit (DataOps intern). Code freeze: 15 Nov 2026. Panel demo: 18 Nov 2026.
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
- Shared display helpers (times, durations, labels, costs) live in frontend/src/format.js;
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
- Company ADC: `gcloud auth application-default login` is blocked by the Workspace admin (access_not_configured); refresh ADC with `gcloud auth login <company email> --update-adc --force` (I run it), then restart uvicorn.
- Pipelines and endpoints run as the service account mlops-pipeline-sa.
- gcloud/bq commands and pipeline runs are run by me in my own terminal,
  not through Claude Code.

## Workflow (agreed 29 Oct)
- After every piece, run the checks yourself: pytest (in .venv), npm run lint (inside frontend/), and curl to read-only routes on localhost:8000. Fix failures before reporting back.
- For cost calculations, use the expected values given in the prompt; don't derive them from the code.
- Commit each piece only after checks pass. Message starts with the part prefix (e.g. "2a: ..."). Run git status first, add files by name (never git add -A or git add .), and never commit config.yaml, .venv, node_modules, frontend/dist, keys or tokens.
- Never run git push --force, git reset --hard, rebase or amend without asking.
- Never run gcloud, bq or gsutil, and never start anything that costs money or deletes cloud resources. Write the command for me instead and I'll run it.
- After a part's code commits pass checks, update docs/DEV_NOTES.md before starting the next part:
  add the part's build-log section (same template), update the connections map, file map,
  part-relations table, PRD checklist and demo cheat sheet if they changed, and add a changelog
  row. Commit it separately as '<part>: dev notes'. Don't rewrite earlier sections unless the
  code they describe changed; if it did, fix the section and say so in the changelog.
  After each part, also add its new tests to the test inventory, re-run pytest, lint and the
  curl checks, paste the fresh outputs with the date and commit hash, and update the
  test-gaps list.