"""Entry point of the MLOps Portal backend (FastAPI)."""

from fastapi import FastAPI

from config import settings

app = FastAPI(title="MLOps Portal")

# The module routers (pipelines, costs, ...) will be added here later.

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
