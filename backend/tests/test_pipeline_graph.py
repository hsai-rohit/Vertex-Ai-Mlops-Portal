"""Tests for the task dependencies behind the execution graph. No Google Cloud calls."""

from fastapi.testclient import TestClient

from config import settings
from main import app
from pipelines import task_dependencies

client = TestClient(app)

FAILED_RUN = "demo-training-pipeline-20261021170000"

def test_g1_dependencies_from_pipeline_spec():
    job_dict = {"pipelineSpec": {"root": {"dag": {"tasks": {
        "load-data": {},
        "train-model": {"dependentTasks": ["load-data"]},
    }}}}}
    assert task_dependencies(job_dict) == {"load-data": [], "train-model": ["load-data"]}

def test_g2_no_pipeline_spec_gives_empty_map():
    assert task_dependencies({"name": "some-run"}) == {}

def test_g3_mock_api_tasks_have_depends_on(monkeypatch):
    # monkeypatch puts the old value back after the test.
    monkeypatch.setitem(settings, "use_mock_data", True)
    response = client.get(f"/api/pipelines/{FAILED_RUN}")
    assert response.status_code == 200
    tasks = {task["task_name"]: task for task in response.json()["tasks"]}
    assert all("depends_on" in task for task in tasks.values())
    assert tasks["save-model"]["depends_on"] == ["train-model"]
