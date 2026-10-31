"""Unit tests for mlops_logger.py. No Google calls: the metadata server is faked."""

import importlib
import json
import re
import socket
from datetime import datetime

import pytest

import mlops_logger

FAKE_METADATA = {
    "instance/service-accounts/default/email": "pipeline-sa@demo-project.iam.gserviceaccount.com",
    "instance/machine-type": "projects/123456789012/machineTypes/e2-highmem-2",
}
JOB_RESOURCE_NAME = (
    "projects/123456789012/locations/asia-south1/pipelineJobs/sample-training-pipeline-20261030120000"
)
JOB_ID = "sample-training-pipeline-20261030120000"


def fake_metadata_server(path):
    return FAKE_METADATA.get(path)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Same starting point for every test: no env overrides, fake metadata server."""
    monkeypatch.delenv("MLOPS_LOG_LEVEL", raising=False)
    monkeypatch.delenv("CLOUD_ML_PROJECT_ID", raising=False)
    monkeypatch.setattr(mlops_logger, "read_metadata_server", fake_metadata_server)


def std_init(monkeypatch, project_env="demo-project", **overrides):
    """The standard init used by most tests (STD); keyword arguments replace defaults.
    project_env is the value Vertex would put in the CLOUD_ML_PROJECT_ID env var."""
    monkeypatch.setenv("CLOUD_ML_PROJECT_ID", project_env)
    arguments = {
        "component_name": "train_model",
        "task_name": "train-model",
        "task_id": "7788",
        "job_resource_name": JOB_RESOURCE_NAME,
        "pipeline_run_id": "0f3c2a5e-1b2c-4d5e-8f90-a1b2c3d4e5f6",
        "pipeline_name": "sample-training-pipeline",
        "pipeline_template": "sample-training-pipeline",
        "container_image": "python:3.11-slim",
    }
    arguments.update(overrides)
    mlops_logger.initialize_logger(**arguments)


def read_lines(capsys):
    """Every printed line, parsed from JSON."""
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


# --- Helpers ---

def test_t1_parse_job_resource_name():
    assert mlops_logger.parse_job_resource_name(JOB_RESOURCE_NAME) == {
        "region": "asia-south1", "job_id": JOB_ID}


def test_t2_parse_job_resource_name_bad_input():
    for value in [None, "", "not-a-resource-name"]:
        assert mlops_logger.parse_job_resource_name(value) == {"region": None, "job_id": None}


def test_t3_component_id_for():
    assert mlops_logger.component_id_for("train_model") == "comp-train-model"
    assert mlops_logger.component_id_for("load_data") == "comp-load-data"


def test_t4_elapsed_seconds():
    assert mlops_logger.elapsed_seconds(100.0, 102.5) == 2.5


# --- Log entries ---

def test_t5_full_entry(monkeypatch, capsys):
    std_init(monkeypatch)
    mlops_logger.log_info("Training started")
    lines = read_lines(capsys)
    assert len(lines) == 1
    entry = lines[0]
    assert entry["severity"] == "INFO"
    assert entry["message"] == "Training started"
    assert entry["gcp"] == {
        "project_id": "demo-project",
        "region": "asia-south1",
        "service_account": "pipeline-sa@demo-project.iam.gserviceaccount.com",
    }
    assert entry["pipeline"] == {
        "pipeline_name": "sample-training-pipeline",
        "pipeline_run_id": "0f3c2a5e-1b2c-4d5e-8f90-a1b2c3d4e5f6",
        "pipeline_job_id": JOB_ID,
        "pipeline_template": "sample-training-pipeline",
        "experiment_name": None,
    }
    assert entry["component"] == {
        "component_name": "train_model",
        "component_id": "comp-train-model",
        "task_id": "7788",
        "task_name": "train-model",
        "task_retry_count": None,
    }
    execution = entry["execution"]
    assert execution["log_level"] == "INFO"
    assert execution["machine_type"] == "e2-highmem-2"
    assert execution["hostname"] == socket.gethostname()
    assert execution["container_image"] == "python:3.11-slim"
    assert execution["duration_seconds"] >= 0
    assert datetime.fromisoformat(execution["timestamp"]).tzinfo is not None
    assert entry["correlation"]["correlation_id"] == JOB_ID
    assert entry["correlation"]["request_id"] is None
    assert "stack_trace" not in entry


def test_t6_trace_id_is_new_per_init(monkeypatch, capsys):
    std_init(monkeypatch)
    mlops_logger.log_info("first")
    std_init(monkeypatch)
    mlops_logger.log_info("second")
    first, second = [line["correlation"]["trace_id"] for line in read_lines(capsys)]
    assert re.fullmatch(r"[0-9a-f]{32}", first)
    assert first != second


def test_t7_metadata_merge(monkeypatch, capsys):
    std_init(monkeypatch, metadata={"retailer": "ACME", "country": "IN"})
    mlops_logger.log_info("a", country="US", sku="SKU-1")
    mlops_logger.log_info("b")
    first, second = read_lines(capsys)
    assert first["metadata"] == {"retailer": "ACME", "country": "US", "sku": "SKU-1"}
    assert second["metadata"] == {"retailer": "ACME", "country": "IN"}


# --- Levels ---

def test_t8_level_filter(monkeypatch, capsys):
    std_init(monkeypatch, level="WARNING")
    mlops_logger.log_debug("d")
    mlops_logger.log_info("i")
    mlops_logger.log_warning("w")
    mlops_logger.log_error("e")
    assert [line["severity"] for line in read_lines(capsys)] == ["WARNING", "ERROR"]


def test_t9_env_var_overrides_level(monkeypatch, capsys):
    monkeypatch.setenv("MLOPS_LOG_LEVEL", "debug")
    std_init(monkeypatch, level="ERROR")
    mlops_logger.log_debug("x")
    lines = read_lines(capsys)
    assert len(lines) == 1
    assert lines[0]["severity"] == "DEBUG"


def test_t10_unknown_level_raises(monkeypatch):
    with pytest.raises(ValueError):
        std_init(monkeypatch, level="VERBOSE")


# --- Exceptions ---

def test_t11_log_exception_has_stack_trace(monkeypatch, capsys):
    std_init(monkeypatch)
    try:
        1 / 0
    except ZeroDivisionError:
        mlops_logger.log_exception("Division failed", step="t11")
    entry = read_lines(capsys)[0]
    assert entry["severity"] == "ERROR"
    assert entry["message"] == "Division failed"
    assert entry["metadata"]["step"] == "t11"
    assert "Traceback (most recent call last)" in entry["stack_trace"]
    assert "ZeroDivisionError" in entry["stack_trace"]


def test_t12_log_exception_outside_except(monkeypatch, capsys):
    std_init(monkeypatch)
    mlops_logger.log_exception("No error here")
    entry = read_lines(capsys)[0]
    assert entry["severity"] == "ERROR"
    assert "stack_trace" not in entry


# --- Robustness ---

def test_t13_works_off_gcp(monkeypatch, capsys):
    monkeypatch.setattr(mlops_logger, "read_metadata_server", lambda path: None)
    mlops_logger.initialize_logger(component_name="train_model")
    mlops_logger.log_info("x")
    entry = read_lines(capsys)[0]
    assert entry["gcp"]["project_id"] is None
    assert entry["gcp"]["service_account"] is None
    assert entry["execution"]["machine_type"] is None


def test_t14_log_before_init(monkeypatch, capsys):
    importlib.reload(mlops_logger)  # fresh module state, as if never initialized
    monkeypatch.setattr(mlops_logger, "read_metadata_server", fake_metadata_server)
    mlops_logger.log_info("before init")
    lines = read_lines(capsys)
    assert len(lines) == 1
    assert lines[0]["severity"] == "INFO"
    assert lines[0]["message"] == "before init"


def test_t15_non_json_metadata_becomes_text(monkeypatch, capsys):
    std_init(monkeypatch)
    mlops_logger.log_info("x", run_date=datetime(2026, 10, 30, 12, 0))
    assert read_lines(capsys)[0]["metadata"]["run_date"] == "2026-10-30 12:00:00"


def test_t16_project_id_argument_wins_over_env(monkeypatch, capsys):
    # On Vertex the env var holds the project NUMBER, so the pipeline passes the ID as an argument
    std_init(monkeypatch, project_env="123456789012", project_id="demo-project")
    mlops_logger.log_info("x")
    assert read_lines(capsys)[0]["gcp"]["project_id"] == "demo-project"
