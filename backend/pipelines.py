"""Module 1: Vertex AI Pipeline Dashboard - lists pipeline runs and one run's details."""

from contextlib import closing
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from fastapi import APIRouter, HTTPException
from google.api_core.exceptions import InvalidArgument, NotFound
from google.cloud import aiplatform

from config import load_mock_data, runs_database_path, settings
import run_store

router = APIRouter()

# Tell the Vertex AI library which project and region to use, once at startup.
aiplatform.init(project=settings["project_id"], location=settings["region"])

# How many Vertex AI calls this server has made since it started (a dict so functions can change it).
VERTEX_CALLS = {"count": 0}


def note_vertex_call(what):
    """Count and print every Vertex AI call, so the demo can show exactly when the portal calls Google."""
    VERTEX_CALLS["count"] += 1
    print(f"[Vertex AI call #{VERTEX_CALLS['count']}] {what}", flush=True)


def fetch_pipeline_job(job_id):
    """Get one pipeline run from Vertex AI (counted)."""
    note_vertex_call(f"PipelineJob.get {job_id}")
    return aiplatform.PipelineJob.get(job_id)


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
    """Return all stored pipeline runs, newest first (for the run pickers; no Vertex AI call)."""
    # Mock mode: return sample runs, so the demo works without calling GCP.
    if settings["use_mock_data"]:
        return load_mock_data("pipelines")
    # Part 9b: read from the local database; the dashboard's Refresh fills it.
    # closing() closes the database connection at the end of the with block.
    with closing(run_store.open_store(runs_database_path())) as connection:
        # SQLite reads LIMIT -1 as "no limit": the pickers need every run.
        return run_store.list_runs(connection, {}, limit=-1)


# The Console only accepts whole seconds in timeRange (fractions make it hang).
CONSOLE_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def logging_url(log_filter, start_time, end_time):
    """Cloud Logging link showing only the logs that match log_filter."""
    if not start_time:
        return None
    start = datetime.fromisoformat(start_time)
    if end_time:
        end = datetime.fromisoformat(end_time)
    else:
        # Still running: show logs up to now, in UTC like Vertex AI's times.
        end = datetime.now(timezone.utc)
    # Dropping the fraction rounds the start down; adding 1 second to the end
    # makes it round up, so the last log line stays inside the window.
    start_text = start.strftime(CONSOLE_TIME_FORMAT)
    end_text = (end + timedelta(seconds=1)).strftime(CONSOLE_TIME_FORMAT)
    # The filter has quotes, "=" and spaces, so it must be URL-encoded.
    # The time range opens the run's own window, not the default "last 1 hour",
    # so older runs don't show an empty page.
    return (
        "https://console.cloud.google.com/logs/query"
        f";query={quote(log_filter, safe='')}"
        # "/" between the two times is written as %2F (URL-encoded), the form the Console accepts.
        f";timeRange={start_text}%2F{end_text}"
        f"?project={settings['project_id']}"
    )


def machine_spec_of(custom_job_name):
    """Machine type, GPUs and boot disk that one step's custom job ran on."""
    # The pipeline run doesn't store these; each step's custom job does.
    try:
        note_vertex_call(f"CustomJob.get {last_part(custom_job_name)}")
        job_data = aiplatform.CustomJob.get(custom_job_name).to_dict()
    except NotFound:
        # Custom job was deleted: without this, the route would wrongly say "Pipeline run not found".
        return no_machine_spec()
    pool = job_data["jobSpec"]["workerPoolSpecs"][0]
    machine = pool.get("machineSpec", {})
    disk = pool.get("diskSpec", {})
    accelerator_type = machine.get("acceleratorType")
    # Vertex writes this placeholder when a step has no GPU.
    if accelerator_type == "ACCELERATOR_TYPE_UNSPECIFIED":
        accelerator_type = None
    return {
        "machine_type": machine.get("machineType"),
        "accelerator_type": accelerator_type,
        "accelerator_count": machine.get("acceleratorCount", 0),
        "boot_disk_type": disk.get("bootDiskType"),
        "boot_disk_size_gb": disk.get("bootDiskSizeGb"),
    }


def no_machine_spec():
    """Spec of a step with no custom job: nothing known, no GPUs."""
    return {"machine_type": None, "accelerator_type": None, "accelerator_count": 0,
            "boot_disk_type": None, "boot_disk_size_gb": None}


def task_to_dict(task, run_start, run_end):
    """Turn one step of a run into a plain dict for the frontend."""
    main_job = task.get("executorDetail", {}).get("containerDetail", {}).get("mainJob")
    custom_job_id = last_part(main_job)
    spec = no_machine_spec()
    task_logging_url = None
    # A step that never ran (NOT_TRIGGERED) has no custom job, so these stay empty.
    if main_job:
        spec = machine_spec_of(main_job)
        task_filter = f'resource.type="ml_job" AND resource.labels.job_id="{custom_job_id}"'
        task_logging_url = logging_url(task_filter, run_start, run_end)
    return {
        "task_name": task.get("taskName"),
        "status": short_status(task.get("state")),
        "start_time": task.get("startTime"),
        "end_time": task.get("endTime"),
        "duration_seconds": duration_seconds(task.get("startTime"), task.get("endTime")),
        **spec,
        "custom_job_id": custom_job_id,
        "logging_url": task_logging_url,
    }


def oldest_first(tasks):
    """Sort steps by start time, oldest first; steps that never started go last."""
    started = [task for task in tasks if task["start_time"]]
    not_started = [task for task in tasks if not task["start_time"]]
    # All times are ISO strings in UTC, so sorting them as text sorts by time.
    started.sort(key=lambda task: task["start_time"])
    return started + not_started


def task_dependencies(job_dict):
    """Map each task name to the task names it waits for (for the execution graph)."""
    # The pipeline's DAG lives in the compiled spec, not in the task details.
    dag_tasks = job_dict.get("pipelineSpec", {}).get("root", {}).get("dag", {}).get("tasks", {})
    return {name: task.get("dependentTasks", []) for name, task in dag_tasks.items()}


def job_details_to_dict(job):
    """Turn one PipelineJob into its details: parameters, steps and log links."""
    job_data = job.to_dict()
    job_id = last_part(job_data.get("name"))
    run_start = job_data.get("startTime")
    run_end = job_data.get("endTime")
    depends = task_dependencies(job_data)
    tasks = []
    for task in job_data.get("jobDetail", {}).get("taskDetails", []):
        # Vertex AI lists the run itself as a "task" named after the Job ID; skip it.
        if task.get("taskName") == job_id:
            continue
        task_info = task_to_dict(task, run_start, run_end)
        task_info["depends_on"] = sorted(depends.get(task.get("taskName"), []))
        tasks.append(task_info)
    run_filter = (
        'resource.type="aiplatform.googleapis.com/PipelineJob" '
        f'AND resource.labels.pipeline_job_id="{job_id}"'
    )
    return {
        "job_id": job_id,
        # Same as job_to_dict; costs.py uses these two to find the run's billing rows.
        "run_id": (job_data.get("labels") or {}).get("vertex-ai-pipelines-run-billing-id", job_id),
        "create_time": job_data.get("createTime"),
        "status": short_status(job_data.get("state")),
        "parameters": job_data.get("runtimeConfig", {}).get("parameterValues", {}),
        "logging_url": logging_url(run_filter, run_start, run_end),
        "tasks": oldest_first(tasks),
    }


@router.get("/api/pipelines/{job_id}")
def get_pipeline_details(job_id: str):
    """Return one run's parameters, steps and Cloud Logging links."""
    if settings["use_mock_data"]:
        details = load_mock_data("pipeline_details")
        if job_id not in details:
            raise HTTPException(status_code=404, detail=f"Pipeline run not found: {job_id}")
        return details[job_id]
    # Part 9b: a finished run never changes, so its stored details are used (no Vertex AI call).
    # A run that is still going, or not stored yet, is asked live so its steps are up to date.
    with closing(run_store.open_store(runs_database_path())) as connection:
        stored = run_store.get_details(connection, job_id)
    if stored and stored["status"] in run_store.FINISHED_STATUSES:
        return stored
    try:
        job = fetch_pipeline_job(job_id)
        return job_details_to_dict(job)
    except (NotFound, InvalidArgument):
        # A wrong or deleted Job ID is the user's mistake (404), not Google's (502).
        # Vertex answers a badly written ID (e.g. "JOB_ID") with InvalidArgument, not NotFound.
        raise HTTPException(status_code=404, detail=f"Pipeline run not found: {job_id}")
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"Could not load pipeline details from Vertex AI: {error}",
        )
