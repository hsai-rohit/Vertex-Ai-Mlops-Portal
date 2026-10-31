"""MLOps logging SDK: structured JSON logs for Vertex AI pipeline steps.

Each log line is one JSON object on stdout. Vertex AI sends a step's stdout to
Cloud Logging, which turns a JSON line into jsonPayload and uses its "severity"
as the entry's level, so no Cloud Logging client is needed.
Vertex adds its own jsonPayload.levelname (INFO for stdout); filter on the entry's severity instead.

Use in a KFP step (mlops_logger.py must be importable in the step's image):
    import mlops_logger
    mlops_logger.initialize_logger(component_name="train_model", task_name=task_name,
        task_id=task_id, job_resource_name=job_resource_name, pipeline_run_id=run_id,
        pipeline_name="sample-training-pipeline", metadata={"retailer": "ACME"})
    mlops_logger.log_info("Training started", model_version="v3")
The pipeline fills those inputs from KFP placeholders at run time (see FIELD SOURCES).
Set the env var MLOPS_LOG_LEVEL to override the level argument.

FIELD SOURCES (field -> where it comes from). Verified on a real Vertex AI run (31 Oct 2026).
    gcp.project_id              argument (the pipeline passes it); fallback env CLOUD_ML_PROJECT_ID,
                                which on Vertex holds the project NUMBER
    gcp.region                  parsed from job_resource_name
    gcp.service_account         metadata server: instance/service-accounts/default/email
    pipeline.pipeline_name      argument
    pipeline.pipeline_run_id    argument (dsl.PIPELINE_JOB_ID_PLACEHOLDER); on Vertex this is the
                                run's billing ID, the same Run ID as the portal dashboard
    pipeline.pipeline_job_id    parsed from job_resource_name
    pipeline.pipeline_template  argument
    pipeline.experiment_name    argument; null if the run has no experiment
    component.component_name    argument
    component.component_id      "comp-" + component name with "_" -> "-" (KFP's naming)
    component.task_id           argument (dsl.PIPELINE_TASK_ID_PLACEHOLDER),
                                Vertex's numeric task ID
    component.task_name         argument (dsl.PIPELINE_TASK_NAME_PLACEHOLDER)
    component.task_retry_count  always null: Vertex doesn't tell a step its attempt number
    execution.timestamp         current UTC time when the line is written
    execution.log_level         level of this line
    execution.duration_seconds  seconds since initialize_logger
    execution.machine_type      metadata server: instance/machine-type; returns nothing inside
                                Vertex pipeline steps (GKE node), so null there; the portal reads
                                it from the step's custom job
    execution.hostname          socket.gethostname()
    execution.container_image   argument (Vertex doesn't expose it inside the container)
    correlation.correlation_id  argument, else pipeline_job_id (links all steps of a run)
    correlation.trace_id        new random id per step execution
    correlation.request_id      argument; null in batch steps (only online requests have one)
    metadata                    init metadata merged with each call's keyword arguments
"""

import json
import os
import socket
import sys
import time
import traceback
import urllib.request
import uuid
from datetime import datetime, timezone

LEVELS = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40}
METADATA_URL = "http://metadata.google.internal/computeMetadata/v1/"

# Set once by initialize_logger and read by every log call in this step.
_state = {"context": None, "metadata": {}, "level": "INFO", "start": None}


def read_metadata_server(path):
    """Read one value from the GCE metadata server; None on any error, so it works off GCP."""
    try:
        request = urllib.request.Request(METADATA_URL + path, headers={"Metadata-Flavor": "Google"})
        with urllib.request.urlopen(request, timeout=1) as response:
            return response.read().decode("utf-8")
    except Exception:
        return None


def parse_job_resource_name(resource_name):
    """Get region and job ID from "projects/<n>/locations/<region>/pipelineJobs/<job>"."""
    parts = (resource_name or "").split("/")
    if (len(parts) == 6 and all(parts) and parts[0] == "projects"
            and parts[2] == "locations" and parts[4] == "pipelineJobs"):
        return {"region": parts[3], "job_id": parts[5]}
    return {"region": None, "job_id": None}


def component_id_for(component_name):
    """KFP names a component "comp-<name>" with dashes in the compiled pipeline spec."""
    return None if component_name is None else "comp-" + component_name.replace("_", "-")


def elapsed_seconds(start, now):
    return round(now - start, 3)


def resolve_level(level):
    """Pick the log level; MLOPS_LOG_LEVEL wins so verbosity changes without code changes."""
    chosen = (os.environ.get("MLOPS_LOG_LEVEL") or level or "INFO").upper()
    if chosen not in LEVELS:
        raise ValueError(f"Unknown log level {chosen!r}, use one of {list(LEVELS)}")
    return chosen


def gcp_info(project_id, region):
    return {
        "project_id": project_id or os.environ.get("CLOUD_ML_PROJECT_ID") or None,
        "region": region,
        "service_account": read_metadata_server("instance/service-accounts/default/email"),
    }


def execution_info(container_image):
    # The metadata server says "projects/<n>/machineTypes/e2-highmem-2"; keep the last part.
    machine_type = read_metadata_server("instance/machine-type")
    return {
        "machine_type": machine_type.rsplit("/", 1)[-1] if machine_type else None,
        "hostname": socket.gethostname(),
        "container_image": container_image,
    }


def initialize_logger(component_name, task_name=None, task_id=None, job_resource_name=None,
                      pipeline_run_id=None, pipeline_name=None, pipeline_template=None,
                      container_image=None, experiment_name=None, project_id=None,
                      correlation_id=None, request_id=None, metadata=None, level="INFO"):
    """Collect the step's context once, so every log call can include it."""
    chosen_level = resolve_level(level)
    job = parse_job_resource_name(job_resource_name)
    _state["context"] = {
        "gcp": gcp_info(project_id, job["region"]),
        "pipeline": {
            "pipeline_name": pipeline_name,
            "pipeline_run_id": pipeline_run_id,
            "pipeline_job_id": job["job_id"],
            "pipeline_template": pipeline_template,
            "experiment_name": experiment_name,
        },
        "component": {
            "component_name": component_name,
            "component_id": component_id_for(component_name),
            "task_id": task_id,
            "task_name": task_name,
            "task_retry_count": None,  # Vertex doesn't tell a step its attempt number
        },
        "execution": execution_info(container_image),
        "correlation": {
            "correlation_id": correlation_id or job["job_id"],
            "trace_id": uuid.uuid4().hex,  # one per step execution
            "request_id": request_id,  # None in batch steps
        },
    }
    _state["metadata"] = dict(metadata or {})
    _state["level"] = chosen_level
    _state["start"] = time.monotonic()


def build_entry(level, message, extra_metadata, stack_trace):
    """Build one log entry: the stored context plus this call's level, message and metadata."""
    context = _state["context"] or {}  # empty groups if initialize_logger wasn't called
    entry = {
        "severity": level,
        "message": message,
        "gcp": context.get("gcp", {}),
        "pipeline": context.get("pipeline", {}),
        "component": context.get("component", {}),
        "execution": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "log_level": level,
            "duration_seconds": elapsed_seconds(_state["start"], time.monotonic()),
            **context.get("execution", {}),
        },
        "correlation": context.get("correlation", {}),
        "metadata": {**_state["metadata"], **(extra_metadata or {})},
    }
    if stack_trace is not None:
        entry["stack_trace"] = stack_trace
    return entry


def write_log(level, message, extra_metadata, stack_trace=None):
    """Print one JSON log line. Never raises: logging must not break a pipeline step."""
    try:
        if LEVELS[level] < LEVELS[_state["level"]]:
            return
        if _state["start"] is None:
            _state["start"] = time.monotonic()  # not initialized: time from first use
        entry = build_entry(level, message, extra_metadata, stack_trace)
        # default=str turns values JSON can't handle (dates, objects) into text.
        print(json.dumps(entry, default=str), flush=True)
    except Exception:
        sys.stderr.write("mlops_logger: could not write a log entry\n")


def log_debug(message, **metadata):
    write_log("DEBUG", message, metadata)


def log_info(message, **metadata):
    write_log("INFO", message, metadata)


def log_warning(message, **metadata):
    write_log("WARNING", message, metadata)


def log_error(message, **metadata):
    write_log("ERROR", message, metadata)


def log_exception(message, **metadata):
    """Log an ERROR with the current exception's stack trace (call it inside an except block)."""
    stack_trace = traceback.format_exc() if sys.exc_info()[0] is not None else None
    write_log("ERROR", message, metadata, stack_trace)
