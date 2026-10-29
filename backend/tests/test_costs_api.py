"""Mock-mode tests for GET /api/costs/{job_id}. No Google Cloud calls.

Expected values were worked out by hand from mock_data.json and agreed on 29 Oct.
"""

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app

client = TestClient(app)

FAILED_RUN = "demo-training-pipeline-20261021170000"
SUCCEEDED_RUN = "demo-training-pipeline-20261020143000"
RUNNING_RUN = "demo-training-pipeline-20261022073000"


@pytest.fixture(autouse=True)
def mock_mode(monkeypatch):
    """Switch on mock mode for every test; monkeypatch puts the old value back afterwards."""
    # All modules share this one settings dict, so changing it here changes it everywhere.
    monkeypatch.setitem(settings, "use_mock_data", True)


def close(value):
    """Compare money to 6 decimal places."""
    return pytest.approx(value, abs=1e-6)


def test_failed_run_cost():
    response = client.get(f"/api/costs/{FAILED_RUN}")
    assert response.status_code == 200
    cost = response.json()
    assert cost["status"] == "FAILED"
    assert cost["compute_cost"] == close(0.03742104)
    assert cost["accelerator_cost"] == close(0)
    assert cost["storage_cost"] == close(0.00190817)
    assert cost["estimated_cost"] == close(0.03932921)
    assert cost["confidence"] == "High"
    assert cost["currency"] == "USD"
    assert cost["actual_cost"] is None
    assert cost["difference"] is None
    assert cost["percent_error"] is None
    assert [task["task_name"] for task in cost["tasks"]] == ["load-data", "train-model", "save-model"]
    assert cost["tasks"][0]["machine_type"] == "e2-highmem-2"
    assert cost["tasks"][0]["duration_seconds"] == 132
    # save-model never ran (NOT_TRIGGERED), so it has no machine type or runtime.
    assert cost["tasks"][2]["machine_type"] is None
    assert cost["tasks"][2]["duration_seconds"] is None


def test_succeeded_run_cost():
    cost = client.get(f"/api/costs/{SUCCEEDED_RUN}").json()
    assert cost["estimated_cost"] == close(0.04796091)
    assert cost["confidence"] == "High"


def test_running_run_is_medium_confidence():
    cost = client.get(f"/api/costs/{RUNNING_RUN}").json()
    assert cost["estimated_cost"] == close(0.04259879)
    assert cost["confidence"] == "Medium"


def test_unknown_run_is_404():
    assert client.get("/api/costs/no-such-run").status_code == 404


def test_no_billing_table_means_export_not_configured(monkeypatch):
    monkeypatch.setitem(settings, "billing_table", "")
    cost = client.get(f"/api/costs/{FAILED_RUN}").json()
    assert cost["billing_export_configured"] is False


def test_pipeline_details_now_include_status():
    details = client.get(f"/api/pipelines/{FAILED_RUN}").json()
    assert details["status"] == "FAILED"
