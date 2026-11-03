"""Entry point of the MLOps Portal backend (FastAPI)."""

import warnings

# Google warns that Python 3.11 support ends in Oct 2027; harmless, hidden for a clean demo terminal
warnings.filterwarnings("ignore", category=FutureWarning, module="google.api_core")

from fastapi import FastAPI

from config import settings
import costs
import custom_models
import deployments
import endpoints
import logs
import models
import pipelines

app = FastAPI(title="MLOps Portal")

app.include_router(pipelines.router)
app.include_router(costs.router)
app.include_router(logs.router)
app.include_router(models.router)
app.include_router(custom_models.router)
app.include_router(deployments.router)
app.include_router(endpoints.router)

# No CORS setup needed: the Vite dev server proxies /api to port 8000.


@app.get("/api/health")
def health():
    """Simple check that the backend is running and reads the config."""
    return {
        "status": "ok",
        "project_id": settings["project_id"],
        "region": settings["region"],
        "use_mock_data": settings["use_mock_data"],
    }
