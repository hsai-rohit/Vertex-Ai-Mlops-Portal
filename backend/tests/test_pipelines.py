"""Tests for the Module 1 run and step mapping in pipelines.py. No Google Cloud calls."""

import pytest
from fastapi import HTTPException
from google.api_core.exceptions import InvalidArgument, NotFound

import pipelines
from config import settings
from pipelines import (
    duration_seconds,
    job_to_dict,
    last_part,
    oldest_first,
    short_status,
    task_to_dict,
    work_out_trigger_type,
)


class FakeJob:
    """Stands in for a Vertex AI PipelineJob (or CustomJob): only to_dict() is used."""

    def __init__(self, data):
        self.data = data

    def to_dict(self):
        return self.data


def use_demo_settings(monkeypatch):
    # Fixed values, so results don't depend on config.yaml.
    monkeypatch.setitem(settings, "project_id", "demo-project")
    monkeypatch.setitem(settings, "region", "us-central1")


def test_p1_last_part():
    assert last_part("projects/123456/locations/asia-south1/pipelineJobs/run-1") == "run-1"
    assert last_part(None) is None


def test_p2_short_status():
    assert short_status("PIPELINE_STATE_SUCCEEDED") == "SUCCEEDED"
    # Task states have no prefix, so they must come back unchanged.
    assert short_status("NOT_TRIGGERED") == "NOT_TRIGGERED"
    assert short_status(None) is None


def test_p3_duration_seconds():
    assert duration_seconds("2026-10-28T16:05:00Z", "2026-10-28T16:12:30Z") == 450
    # Fractions of a second must not break the parsing.
    assert duration_seconds("2026-10-28T16:05:00.500000Z", "2026-10-28T16:05:10.500000Z") == 10
    assert duration_seconds(None, None) is None


def test_p4_work_out_trigger_type():
    scheduled = {"scheduleName": "projects/p/locations/r/schedules/s1", "labels": {"trigger": "api"}}
    # A schedule wins over the label.
    assert work_out_trigger_type(scheduled) == "Scheduled"
    assert work_out_trigger_type({"labels": {"trigger": "api"}}) == "API"
    # Vertex AI can send labels as None; that must not crash.
    assert work_out_trigger_type({"labels": None}) == "Manual"
    assert work_out_trigger_type({}) == "Manual"


def test_p5_job_to_dict_full_run(monkeypatch):
    use_demo_settings(monkeypatch)
    labels = {"vertex-ai-pipelines-run-billing-id": "987654321", "trigger": "api"}
    job = FakeJob({
        "name": "projects/123456/locations/asia-south1/pipelineJobs/sample-training-pipeline-20261028160441",
        "displayName": "sample-training-pipeline",
        "labels": labels,
        "state": "PIPELINE_STATE_FAILED",
        "createTime": "2026-10-28T16:04:41Z",
        "startTime": "2026-10-28T16:05:00Z",
        "endTime": "2026-10-28T16:12:30Z",
        "pipelineSpec": {"pipelineInfo": {"name": "sample-training-pipeline"}},
        "serviceAccount": "mlops-pipeline-sa@demo-project.iam.gserviceaccount.com",
    })
    assert job_to_dict(job) == {
        "pipeline_name": "sample-training-pipeline",
        "run_id": "987654321",
        "job_id": "sample-training-pipeline-20261028160441",
        "status": "FAILED",
        "create_time": "2026-10-28T16:04:41Z",
        "start_time": "2026-10-28T16:05:00Z",
        "end_time": "2026-10-28T16:12:30Z",
        "duration_seconds": 450,
        "template_name": "sample-training-pipeline",
        "region": "us-central1",
        "trigger_type": "API",
        "labels": labels,
        "service_account": "mlops-pipeline-sa@demo-project.iam.gserviceaccount.com",
        # From settings, NOT the project number 123456 in the resource name.
        "project_id": "demo-project",
    }


def test_p6_job_to_dict_run_not_started(monkeypatch):
    use_demo_settings(monkeypatch)
    job = FakeJob({
        "name": "projects/123456/locations/asia-south1/pipelineJobs/run-2",
        "state": "PIPELINE_STATE_PENDING",
    })
    result = job_to_dict(job)
    # No billing label yet, so run_id falls back to the Job ID.
    assert result["run_id"] == "run-2"
    assert result["status"] == "PENDING"
    assert result["labels"] == {}
    assert result["duration_seconds"] is None
    assert result["template_name"] is None
    assert result["trigger_type"] == "Manual"
    assert result["service_account"] is None


def test_p7_task_that_never_ran(monkeypatch):
    use_demo_settings(monkeypatch)

    def must_not_be_called(name):
        raise AssertionError("a step with no custom job must not call Vertex AI")

    monkeypatch.setattr(pipelines, "machine_spec_of", must_not_be_called)
    task = {"taskName": "save-model", "state": "NOT_TRIGGERED"}
    result = task_to_dict(task, "2026-10-28T16:05:00Z", "2026-10-28T16:12:30Z")
    assert result["task_name"] == "save-model"
    assert result["status"] == "NOT_TRIGGERED"
    assert result["machine_type"] is None
    assert result["accelerator_type"] is None
    assert result["accelerator_count"] == 0
    assert result["boot_disk_type"] is None
    assert result["boot_disk_size_gb"] is None
    assert result["custom_job_id"] is None
    assert result["logging_url"] is None
    assert result["duration_seconds"] is None


def test_p8_task_that_ran(monkeypatch):
    use_demo_settings(monkeypatch)
    # Pretend Vertex AI answered, so no Google Cloud call happens.
    spec = {"machine_type": "e2-highmem-2", "accelerator_type": None, "accelerator_count": 0,
            "boot_disk_type": "pd-ssd", "boot_disk_size_gb": 100}
    monkeypatch.setattr(pipelines, "machine_spec_of", lambda name: spec)
    task = {
        "taskName": "train-model",
        "state": "FAILED",
        "startTime": "2026-10-28T16:06:00Z",
        "endTime": "2026-10-28T16:07:22Z",
        "executorDetail": {"containerDetail": {
            "mainJob": "projects/123456/locations/asia-south1/customJobs/444",
        }},
    }
    result = task_to_dict(task, "2026-10-28T16:05:00.500000Z", "2026-10-28T16:12:30.200000Z")
    assert result["custom_job_id"] == "444"
    assert result["machine_type"] == "e2-highmem-2"
    assert result["accelerator_type"] is None
    assert result["accelerator_count"] == 0
    assert result["boot_disk_type"] == "pd-ssd"
    assert result["boot_disk_size_gb"] == 100
    assert result["duration_seconds"] == 82
    # Start rounded down to whole seconds, end + 1 s.
    assert result["logging_url"] == (
        "https://console.cloud.google.com/logs/query;query=resource.type%3D%22ml_job%22"
        "%20AND%20resource.labels.job_id%3D%22444%22;"
        "timeRange=2026-10-28T16:05:00Z%2F2026-10-28T16:12:31Z?project=demo-project"
    )


def test_p9_oldest_first():
    task_a = {"task_name": "A", "start_time": "2026-10-28T16:05:00Z"}
    task_b = {"task_name": "B", "start_time": "2026-10-28T16:08:00Z"}
    task_c = {"task_name": "C", "start_time": None}
    ordered = oldest_first([task_b, task_a, task_c])
    # Steps that never started go last.
    assert [task["task_name"] for task in ordered] == ["A", "B", "C"]


def test_p10_machine_spec_of(monkeypatch):
    name = "projects/p/locations/r/customJobs/444"
    # (a) A step with a GPU and a boot disk.
    gpu_job = FakeJob({"jobSpec": {"workerPoolSpecs": [{
        "machineSpec": {"machineType": "n1-standard-4", "acceleratorType": "NVIDIA_TESLA_T4",
                        "acceleratorCount": 1},
        "diskSpec": {"bootDiskType": "pd-ssd", "bootDiskSizeGb": 100},
    }]}})
    monkeypatch.setattr(pipelines.aiplatform.CustomJob, "get", lambda job_name: gpu_job)
    assert pipelines.machine_spec_of(name) == {
        "machine_type": "n1-standard-4", "accelerator_type": "NVIDIA_TESLA_T4",
        "accelerator_count": 1, "boot_disk_type": "pd-ssd", "boot_disk_size_gb": 100,
    }

    # (b) Only a machine type: no GPU, disk unknown.
    plain_job = FakeJob(
        {"jobSpec": {"workerPoolSpecs": [{"machineSpec": {"machineType": "e2-highmem-2"}}]}}
    )
    monkeypatch.setattr(pipelines.aiplatform.CustomJob, "get", lambda job_name: plain_job)
    assert pipelines.machine_spec_of(name) == {
        "machine_type": "e2-highmem-2", "accelerator_type": None,
        "accelerator_count": 0, "boot_disk_type": None, "boot_disk_size_gb": None,
    }

    def deleted_job(job_name):
        raise NotFound("gone")

    # (c) A deleted custom job gives empty values instead of an error.
    monkeypatch.setattr(pipelines.aiplatform.CustomJob, "get", deleted_job)
    assert pipelines.machine_spec_of(name) == {
        "machine_type": None, "accelerator_type": None,
        "accelerator_count": 0, "boot_disk_type": None, "boot_disk_size_gb": None,
    }


@pytest.mark.parametrize("error", [NotFound("gone"), InvalidArgument("Invalid PipelineJob resource name")])
def test_p11_unknown_or_badly_written_job_id_is_404(monkeypatch, error):
    # Vertex says NotFound for a deleted run but InvalidArgument for a badly written ID.
    def fail(job_id):
        raise error

    monkeypatch.setitem(settings, "use_mock_data", False)
    monkeypatch.setattr(pipelines.aiplatform.PipelineJob, "get", fail)
    with pytest.raises(HTTPException) as caught:
        pipelines.get_pipeline_details("JOB_ID")
    assert caught.value.status_code == 404
