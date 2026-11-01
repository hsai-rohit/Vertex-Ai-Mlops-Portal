"""Tests for backend/logs.py. No Google Cloud calls. Expected values agreed in the 3b chat on 1 Nov, shapes copied from a real run."""

from collections import Counter

import pytest
from fastapi.testclient import TestClient

import logs
from config import settings
from main import app

client = TestClient(app)

FAILED_RUN = "demo-training-pipeline-20261021170000"
SUCCEEDED_RUN = "demo-training-pipeline-20261020143000"
RUNNING_RUN = "demo-training-pipeline-20261022073000"

TASK_NAMES = {"111": "load-data", "222": "train-model"}


def test_run_filter_with_steps():
    assert logs.run_log_filter("run-1", ["111", "222"]) == (
        '(resource.type="aiplatform.googleapis.com/PipelineJob" AND resource.labels.pipeline_job_id="run-1") '
        'OR (resource.type="ml_job" AND (resource.labels.job_id="111" OR resource.labels.job_id="222"))'
    )


def test_run_filter_without_steps():
    assert logs.run_log_filter("run-1", []) == (
        '(resource.type="aiplatform.googleapis.com/PipelineJob" AND resource.labels.pipeline_job_id="run-1")'
    )


def test_api_filter_adds_start_time():
    result = logs.api_log_filter("A OR B", "2026-10-31T07:25:38.123456Z")
    assert result == 'timestamp>="2026-10-31T07:25:38.123456Z" AND (A OR B)'


def test_task_names_skip_steps_that_never_ran():
    tasks = [
        {"task_name": "load-data", "custom_job_id": "111"},
        {"task_name": "train-model", "custom_job_id": "222"},
        {"task_name": "save-model", "custom_job_id": None},
    ]
    assert logs.task_names_by_job(tasks) == TASK_NAMES


def test_sdk_entry_severity_wins_over_levelname():
    raw = {
        "insertId": "a1",
        "timestamp": "2026-10-31T07:31:02.500000Z",
        "severity": "ERROR",
        "resource": {"type": "ml_job", "labels": {"job_id": "222"}},
        "jsonPayload": {
            "message": "Training failed",
            "levelname": "INFO",
            "component": {"task_name": "train-model"},
            "stack_trace": "Traceback (most recent call last):\nValueError: Deliberate failure",
        },
    }
    assert logs.entry_to_dict(raw, TASK_NAMES) == {
        "insert_id": "a1",
        "timestamp": "2026-10-31T07:31:02.500000Z",
        "severity": "ERROR",
        "task_name": "train-model",
        "message": "Training failed",
        "payload": raw["jsonPayload"],
    }


def test_text_entry():
    raw = {
        "insertId": "a2",
        "timestamp": "2026-10-31T07:28:00.000000Z",
        "severity": "INFO",
        "resource": {"type": "ml_job", "labels": {"job_id": "111"}},
        "textPayload": "Job is running.",
    }
    row = logs.entry_to_dict(raw, TASK_NAMES)
    assert row["task_name"] == "load-data"
    assert row["message"] == "Job is running."
    assert row["payload"] is None


def test_run_level_entry_with_message():
    raw = {
        "insertId": "a3",
        "timestamp": "2026-10-31T07:25:43.173353Z",
        "severity": "INFO",
        "resource": {"type": "aiplatform.googleapis.com/PipelineJob", "labels": {"pipeline_job_id": "run-1"}},
        "jsonPayload": {"message": "Using system cache key.", "payload": {"container": {}}},
    }
    row = logs.entry_to_dict(raw, TASK_NAMES)
    assert row["task_name"] == "Run level"
    assert row["message"] == "Using system cache key."


def test_no_severity_no_message_shows_json():
    raw = {
        "insertId": "a4",
        "timestamp": "2026-10-31T07:29:00.000000Z",
        "resource": {"type": "ml_job", "labels": {"job_id": "111"}},
        "jsonPayload": {"levelname": "INFO", "status": "ok"},
    }
    row = logs.entry_to_dict(raw, TASK_NAMES)
    assert row["severity"] == "DEFAULT"
    assert row["message"] == '{"levelname": "INFO", "status": "ok"}'


def test_empty_stderr_line_stays_empty():
    raw = {
        "insertId": "a5",
        "timestamp": "2026-10-31T07:29:30.000000Z",
        "severity": "ERROR",
        "resource": {"type": "ml_job", "labels": {"job_id": "111"}},
        "jsonPayload": {"levelname": "ERROR", "message": ""},
    }
    row = logs.entry_to_dict(raw, TASK_NAMES)
    assert row["severity"] == "ERROR"
    assert row["message"] == ""


def test_task_event_message():
    raw = {
        "insertId": "a6",
        "timestamp": "2026-10-31T07:38:38.353592Z",
        "severity": "ERROR",
        "resource": {"type": "aiplatform.googleapis.com/PipelineJob", "labels": {"pipeline_job_id": "run-1"}},
        "jsonPayload": {
            "taskName": "Train model",
            "payload": {
                "state": "FAILED",
                "taskName": "Train model",
                "error": {"code": 3, "message": "The replica workerpool0-0 exited with a non-zero status of 1."},
            },
        },
    }
    row = logs.entry_to_dict(raw, TASK_NAMES)
    assert row["task_name"] == "Run level"
    assert row["message"] == "Train model: FAILED - The replica workerpool0-0 exited with a non-zero status of 1."


def test_run_event_with_error():
    raw = {
        "jsonPayload": {
            "pipelineName": "sample-training-pipeline",
            "state": "PIPELINE_STATE_FAILED",
            "error": {"code": 9, "message": " The DAG failed because some tasks failed."},
        }
    }
    assert logs.entry_message(raw) == "Pipeline run: FAILED - The DAG failed because some tasks failed."


def test_run_event_without_error():
    raw = {"jsonPayload": {"pipelineName": "sample-training-pipeline", "state": "PIPELINE_STATE_RUNNING"}}
    assert logs.entry_message(raw) == "Pipeline run: RUNNING"


class TestLogsApi:
    """Mock-mode tests for GET /api/logs/{job_id}. The fixture is only for this class,
    so the pure-function tests above run without it."""

    @pytest.fixture(autouse=True)
    def mock_mode(self, monkeypatch):
        # monkeypatch puts the old value back after each test.
        monkeypatch.setitem(settings, "use_mock_data", True)

    def get_entries(self, job_id):
        response = client.get(f"/api/logs/{job_id}")
        assert response.status_code == 200
        return response.json()["entries"]

    def test_failed_run_oldest_first(self):
        response = client.get(f"/api/logs/{FAILED_RUN}")
        assert response.status_code == 200
        body = response.json()
        entries = body["entries"]
        assert body["job_id"] == FAILED_RUN
        assert body["max_entries"] == 500
        assert len(entries) == 15
        timestamps = [entry["timestamp"] for entry in entries]
        assert timestamps == sorted(timestamps)
        assert entries[0]["message"] == "Pipeline run: RUNNING"
        assert entries[-1]["message"] == (
            "Pipeline run: FAILED - The DAG failed because some tasks failed. The failed tasks are: [train-model]."
        )

    def test_failed_run_counts(self):
        entries = self.get_entries(FAILED_RUN)
        assert Counter(entry["severity"] for entry in entries) == {"INFO": 8, "ERROR": 5, "DEBUG": 1, "WARNING": 1}
        assert Counter(entry["task_name"] for entry in entries) == {"Run level": 5, "load-data": 5, "train-model": 5}
        assert len([entry for entry in entries if entry["payload"] is None]) == 3

    def test_sdk_error_entry(self):
        entries = self.get_entries(FAILED_RUN)
        entry = next(entry for entry in entries if entry["message"] == "Training failed")
        assert entry["severity"] == "ERROR"
        assert entry["task_name"] == "train-model"
        assert entry["payload"]["levelname"] == "INFO"
        assert entry["payload"]["stack_trace"].endswith(
            "ValueError: Deliberate failure (fail_on_purpose=True) for the dashboard demo\n"
        )
        assert entry["payload"]["pipeline"]["pipeline_run_id"] == "2222222222222222222"

    def test_logging_url(self):
        url = client.get(f"/api/logs/{FAILED_RUN}").json()["logging_url"]
        assert url.startswith("https://console.cloud.google.com/logs/query;query=")
        assert ";timeRange=2026-10-21T11:30:00Z%2F" in url
        assert "5555555555555555502" in url
        assert url.endswith(f"?project={settings['project_id']}")

    def test_succeeded_and_running_runs(self):
        entries = self.get_entries(SUCCEEDED_RUN)
        assert len(entries) == 5
        assert Counter(entry["task_name"] for entry in entries) == {
            "Run level": 2, "load-data": 1, "train-model": 1, "save-model": 1,
        }
        assert len(self.get_entries(RUNNING_RUN)) == 3

    def test_unknown_run_is_404(self):
        response = client.get("/api/logs/no-such-run")
        assert response.status_code == 404
        assert response.json()["detail"] == "Pipeline run not found: no-such-run"

    def test_cloud_logging_error_is_502(self, monkeypatch):
        def broken(job_id, log_filter):
            raise RuntimeError("boom")

        monkeypatch.setattr(logs, "load_raw_entries", broken)
        response = client.get(f"/api/logs/{FAILED_RUN}")
        assert response.status_code == 502
        detail = response.json()["detail"]
        assert detail.startswith("Could not load logs from Cloud Logging:")
        assert "boom" in detail
