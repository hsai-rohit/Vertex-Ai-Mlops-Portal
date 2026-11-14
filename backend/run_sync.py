"""Pages of pipeline runs from the local database, and Refresh from Vertex AI.

- GET  /api/pipeline-runs          reads ONLY the database (zero Vertex AI calls).
- POST /api/pipeline-runs/refresh  asks Vertex AI only for new runs and for runs that
                                   were not finished last time. Finished runs are skipped.
"""

from contextlib import closing

from fastapi import APIRouter, HTTPException, Query
from google.cloud import aiplatform

from config import load_mock_data, runs_database_path, settings
import costs
import pipelines
import run_store

router = APIRouter()


def save_with_cost(connection, run, details):
    """Store a run together with its estimated cost, worked out by the same formula as the per-run cost."""
    estimate = costs.estimate_run_cost(details["tasks"], details["status"], settings["pricing"])
    run_store.save_run(connection, run, details, estimate["estimated_cost"], estimate["confidence"])


def load_mock_runs(connection):
    """Copy the sample runs from mock_data.json into a database (mock mode)."""
    details = load_mock_data("pipeline_details")
    for run in load_mock_data("pipelines"):
        save_with_cost(connection, run, details[run["job_id"]])


def open_runs_db():
    """The real database file, or in mock mode a database in memory filled with the sample runs."""
    if settings["use_mock_data"]:
        # ":memory:" = a database that lives only until it is closed; the file is never touched.
        connection = run_store.open_store(":memory:")
        load_mock_runs(connection)
        return connection
    return run_store.open_store(runs_database_path())


@router.get("/api/pipeline-runs")
def get_pipeline_runs(
    page: int = Query(0, ge=0),  # page numbers start at 0, like MUI's TablePagination
    page_size: int = Query(10, ge=1, le=100),
    search: str = "",
    status: str = "ALL",
    from_time: str = "",
    to_time: str = "",
    newest_first: bool = True,
):
    """One page of stored runs that match the filters, plus how many match in total."""
    filters = {"search": search, "status": status, "from_time": from_time, "to_time": to_time}
    with closing(open_runs_db()) as connection:
        total = run_store.count_runs(connection, filters)
        runs = run_store.list_runs(connection, filters, page_size, page * page_size, newest_first)
    return {"runs": runs, "total": total, "page": page, "page_size": page_size}


def new_job_ids(connection):
    """Job IDs of runs in Vertex AI that are newer than the newest stored run (one list call)."""
    newest = run_store.newest_create_time(connection)
    # Vertex AI filters on its side, so only new runs come back. No filter = first Refresh, get all.
    # ">=" not ">": a run created at the same moment as the newest stored one must not be skipped
    # forever. The newest stored run itself comes back too, and the check below skips it.
    filter_text = f'create_time>="{newest}"' if newest else None
    pipelines.note_vertex_call(f"PipelineJob.list filter={filter_text}")
    jobs = aiplatform.PipelineJob.list(filter=filter_text, order_by="create_time desc")
    # Skip runs that are already stored (the newest one always comes back because of ">=").
    return [job.name for job in jobs if run_store.get_details(connection, job.name) is None]


def fetch_and_save(connection, job_id):
    """Ask Vertex AI for one run (and its steps' machines), then store it."""
    job = pipelines.fetch_pipeline_job(job_id)
    details = pipelines.job_details_to_dict(job)
    save_with_cost(connection, pipelines.job_to_dict(job), details)


def sync_runs(connection):
    """Fetch new and unfinished runs into the database; returns what was done."""
    unfinished = run_store.get_unfinished_job_ids(connection)
    skipped = run_store.count_runs(connection, {}) - len(unfinished)
    new_ids = new_job_ids(connection)
    for job_id in new_ids + unfinished:
        fetch_and_save(connection, job_id)
    return {"new_runs": len(new_ids), "updated_runs": len(unfinished), "skipped_finished": skipped}


@router.get("/api/cost-per-pipeline")
def get_cost_per_pipeline():
    """Estimated cost per pipeline from the stored runs (works without a billing export; no Vertex AI call)."""
    with closing(open_runs_db()) as connection:
        rows = run_store.cost_per_pipeline(connection)
    return {"currency": settings["pricing"]["currency"], "pipelines": rows}


@router.post("/api/pipeline-runs/refresh")
def refresh_runs():
    """Refresh button: bring the database up to date and say how many Vertex AI calls it took."""
    if settings["use_mock_data"]:
        # Mock mode never calls Google; the sample runs are always "up to date".
        return {"new_runs": 0, "updated_runs": 0, "skipped_finished": 0, "vertex_calls": 0}
    calls_before = pipelines.VERTEX_CALLS["count"]
    try:
        with closing(open_runs_db()) as connection:
            result = sync_runs(connection)
    except Exception as error:
        # Same 502 as the other Vertex AI routes, e.g. when the gcloud login has expired.
        raise HTTPException(status_code=502, detail=f"Could not refresh runs from Vertex AI: {error}")
    result["vertex_calls"] = pipelines.VERTEX_CALLS["count"] - calls_before
    print(f"[Refresh] {result}", flush=True)
    return result
