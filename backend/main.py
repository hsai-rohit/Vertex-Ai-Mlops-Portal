"""Entry point of the MLOps Portal backend (FastAPI)."""

import warnings
from pathlib import Path

# Google warns that Python 3.11 support ends in Oct 2027; harmless, hidden for a clean demo terminal
warnings.filterwarnings("ignore", category=FutureWarning, module="google.api_core")

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from config import settings
import costs
import custom_models
import deployments
import endpoints
import logs
import models
import pipelines
import run_sync

app = FastAPI(title="MLOps Portal")

app.include_router(pipelines.router)
app.include_router(run_sync.router)
app.include_router(costs.router)
app.include_router(logs.router)
app.include_router(models.router)
app.include_router(custom_models.router)
app.include_router(deployments.router)
app.include_router(endpoints.router)

# No CORS setup needed: in development the Vite dev server proxies /api to port 8000,
# and in the container the frontend is served from this same app (same origin).


@app.get("/api/health")
def health():
    """Simple check that the backend is running and reads the config."""
    return {
        "status": "ok",
        "project_id": settings["project_id"],
        "region": settings["region"],
        "use_mock_data": settings["use_mock_data"],
    }


# Serve the built React app (frontend/dist) from this same server, for the container.
# Registered last, so /api/... routes and /docs (added above) still win over it.
# html=True serves index.html at "/"; no fallback route is needed because the app has no router.
# Only mounted when a build exists, so `npm run dev` (Vite on :5173) and pytest are unaffected.
FRONTEND_DIST = Path(__file__).parent.parent / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
