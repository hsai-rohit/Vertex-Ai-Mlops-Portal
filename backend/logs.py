"""Module 3: Logging Viewer - recent Cloud Logging entries of one pipeline run."""

import json

from fastapi import APIRouter, HTTPException
# Alias because Python has its own logging module.
from google.cloud import logging as cloud_logging

from config import load_mock_data, settings
import pipelines

router = APIRouter()

# Task name for entries about the whole run, not one step (same wording as the
# Run level row in the cost table). Vertex's run-level events name tasks by
# display name (e.g. "Train model"), so they can't be matched to a step reliably.
RUN_LEVEL = "Run level"

# Newest entries loaded per run; the real failed sample run has 169.
MAX_ENTRIES = 500


def run_log_filter(job_id, custom_job_ids):
    """Cloud Logging filter for one run: run-level entries plus every step's entries."""
    # In the Logging query language OR binds tighter than AND, so every group gets brackets.
    run_group = (
        '(resource.type="aiplatform.googleapis.com/PipelineJob" '
        f'AND resource.labels.pipeline_job_id="{job_id}")'
    )
    if not custom_job_ids:
        return run_group
    job_parts = [f'resource.labels.job_id="{job}"' for job in custom_job_ids]
    step_group = f'(resource.type="ml_job" AND ({" OR ".join(job_parts)}))'
    return f"{run_group} OR {step_group}"


def api_log_filter(run_filter, create_time):
    """The run filter with a start time, for the Logging API call."""
    # The google-cloud-logging client adds "last 24 hours only" to any filter
    # without the word timestamp (_add_defaults_to_filter in logging_v2/_helpers.py),
    # so older runs would show nothing. Starting at the run's creation time also
    # keeps the search small.
    return f'timestamp>="{create_time}" AND ({run_filter})'


def task_names_by_job(tasks):
    """Map each step's custom job ID to its task name, e.g. {"111": "load-data"}."""
    names = {}
    for task in tasks:
        # Steps that never ran have no custom job, so they have no logs either.
        if task["custom_job_id"] is not None:
            names[task["custom_job_id"]] = task["task_name"]
    return names


def event_message(payload):
    """One line for a Vertex state-change event, or None if payload is not one."""
    # Run events keep "state" at the top; task events keep it one level down in "payload".
    event = payload.get("payload", payload)
    if not isinstance(event, dict) or "state" not in event:
        return None
    text = f"{event.get('taskName', 'Pipeline run')}: {pipelines.short_status(event['state'])}"
    if "error" in event:
        # Vertex's error messages can start with a space.
        text += " - " + event["error"].get("message", "").strip()
    return text


def entry_message(raw):
    """The readable message of one log entry."""
    if "textPayload" in raw:
        return raw["textPayload"]
    if "jsonPayload" not in raw:
        return ""
    payload = raw["jsonPayload"]
    # An empty message (e.g. a blank stderr line) stays empty instead of showing JSON.
    if "message" in payload:
        return payload["message"]
    # Most run-level entries have no message: they are Vertex state-change events.
    return event_message(payload) or json.dumps(payload)


def entry_to_dict(raw, task_names):
    """Turn one Cloud Logging entry (JSON shape) into a plain dict for the frontend."""
    job_id = raw.get("resource", {}).get("labels", {}).get("job_id")
    return {
        "insert_id": raw.get("insertId"),
        "timestamp": raw.get("timestamp"),
        # Use the top-level severity, never jsonPayload.levelname (Vertex sets it to
        # INFO on every stdout line). The API leaves severity out when it is DEFAULT.
        "severity": raw.get("severity", "DEFAULT"),
        # Run-level entries have no job_id label, so they become RUN_LEVEL.
        "task_name": task_names.get(job_id, RUN_LEVEL),
        "message": entry_message(raw),
        "payload": raw.get("jsonPayload"),
    }


def read_log_entries(log_filter):
    """Newest MAX_ENTRIES Cloud Logging entries that match log_filter."""
    # Created here, not at import, so mock mode and the tests never need Google
    # credentials (same as billing.py's query).
    client = cloud_logging.Client(project=settings["project_id"])
    # The API sends 50 entries per page by default, so a run with a few hundred
    # lines needed several round trips (~2 s each); one page of up to MAX_ENTRIES
    # (the API allows 1000) is one request.
    entries = client.list_entries(
        filter_=log_filter,
        order_by=cloud_logging.DESCENDING,
        max_results=MAX_ENTRIES,
        page_size=MAX_ENTRIES,
    )
    # Same JSON shape as `gcloud logging read --format=json`, so real and mock
    # entries go through the same entry_to_dict.
    return [entry.to_api_repr() for entry in entries]


def load_raw_entries(job_id, log_filter):
    """A run's raw log entries, newest first: from mock_data.json or Cloud Logging."""
    if settings["use_mock_data"]:
        return load_mock_data("logs").get(job_id, [])
    return read_log_entries(log_filter)


@router.get("/api/logs/{job_id}")
def get_run_logs(job_id: str):
    """Return one run's recent log entries (run level and every step), oldest first."""
    # Reuses the run-details route's mock mode and 404 / 502, like costs.py does.
    details = pipelines.get_pipeline_details(job_id)
    task_names = task_names_by_job(details["tasks"])
    run_filter = run_log_filter(job_id, list(task_names))
    try:
        raw_entries = load_raw_entries(job_id, api_log_filter(run_filter, details["create_time"]))
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Could not load logs from Cloud Logging: {error}")
    entries = [entry_to_dict(raw, task_names) for raw in raw_entries]
    # The API returns newest first so MAX_ENTRIES keeps the newest; we show them
    # oldest first (like Logs Explorer and a log file) because many lines share one
    # timestamp and multi-line output such as a traceback would read upside down.
    entries.reverse()
    return {
        "job_id": job_id,
        # Same filter without the timestamp: the Console link carries its own
        # time range (run creation -> now).
        "logging_url": pipelines.logging_url(run_filter, details["create_time"], None),
        "max_entries": MAX_ENTRIES,
        "entries": entries,
    }
