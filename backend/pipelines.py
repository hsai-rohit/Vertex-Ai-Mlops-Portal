"""Module 1: Vertex AI Pipeline Dashboard - lists Vertex AI pipeline runs."""

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from google.cloud import aiplatform

from config import load_mock_data, settings

router = APIRouter()

# Tell the Vertex AI library which project and region to use, once at startup.
aiplatform.init(project=settings["project_id"], location=settings["region"])


def last_part(resource_name):
    """Return the text after the last "/" (the Job ID in a full resource name)."""
    if not resource_name:
        return None
    return resource_name.split("/")[-1]


def short_status(state):
    """Turn "PIPELINE_STATE_SUCCEEDED" into "SUCCEEDED" so it is easier to read."""
    if not state:
        return None
    return state.replace("PIPELINE_STATE_", "")


def duration_seconds(start_time, end_time):
    """Whole seconds between two ISO time strings, or None if not started yet."""
    if not start_time:
        return None
    start = datetime.fromisoformat(start_time)
    if end_time:
        end = datetime.fromisoformat(end_time)
    else:
        # Still running: measure until now, in UTC like Vertex AI's times.
        end = datetime.now(timezone.utc)
    return int((end - start).total_seconds())


def work_out_trigger_type(job_data):
    """Say how a run was started: "Scheduled", "API" or "Manual"."""
    # Vertex AI only records schedules (scheduleName). API runs are marked by
    # our own "trigger: api" label; anything else counts as a manual run.
    if job_data.get("scheduleName"):
        return "Scheduled"
    labels = job_data.get("labels") or {}
    if labels.get("trigger") == "api":
        return "API"
    return "Manual"


def job_to_dict(job):
    """Turn one Vertex AI PipelineJob into a plain dict for the frontend."""
    job_data = job.to_dict()
    labels = job_data.get("labels") or {}
    job_id = last_part(job_data.get("name"))
    pipeline_info = job_data.get("pipelineSpec", {}).get("pipelineInfo", {})
    return {
        "pipeline_name": job_data.get("displayName"),
        # Vertex AI puts the numeric run ID in this label; fall back to the Job ID.
        "run_id": labels.get("vertex-ai-pipelines-run-billing-id", job_id),
        "job_id": job_id,
        "status": short_status(job_data.get("state")),
        "create_time": job_data.get("createTime"),
        "start_time": job_data.get("startTime"),
        "end_time": job_data.get("endTime"),
        "duration_seconds": duration_seconds(
            job_data.get("startTime"), job_data.get("endTime")
        ),
        "template_name": pipeline_info.get("name"),
        "region": settings["region"],
        "trigger_type": work_out_trigger_type(job_data),
        "labels": labels,
        "service_account": job_data.get("serviceAccount"),
        # The resource name holds the project NUMBER, not the ID, so use settings.
        "project_id": settings["project_id"],
    }


@router.get("/api/pipelines")
def list_pipelines():
    """Return all pipeline runs in the project, newest first."""
    # Mock mode: return sample runs, so the demo works without calling GCP.
    if settings["use_mock_data"]:
        return load_mock_data("pipelines")
    try:
        jobs = aiplatform.PipelineJob.list(order_by="create_time desc")
    except Exception as error:
        # A clear 502 ("problem talking to Google") instead of a bare 500,
        # so the frontend can show it, e.g. when the gcloud login has expired.
        raise HTTPException(
            status_code=502,
            detail=f"Could not load pipelines from Vertex AI: {error}",
        )
    return [job_to_dict(job) for job in jobs]
