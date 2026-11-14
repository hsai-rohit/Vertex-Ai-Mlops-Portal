"""Tests for backend/logs.py. No Google Cloud calls. Expected values worked out by hand and agreed beforehand, shapes copied from a real run."""

import logs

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
