"""Mock-mode tests for GET /api/costs/{job_id}. No Google Cloud calls.

Expected values were worked out by hand from mock_data.json and agreed on 29 Oct.
"""

import pytest
from fastapi.testclient import TestClient

import costs
from config import settings
from main import app
from test_costs import TEST_PRICING

client = TestClient(app)

FAILED_RUN = "demo-training-pipeline-20261021170000"
SUCCEEDED_RUN = "demo-training-pipeline-20261020143000"
RUNNING_RUN = "demo-training-pipeline-20261022073000"


@pytest.fixture(autouse=True)
def mock_mode(monkeypatch):
    """Switch on mock mode for every test; monkeypatch puts the old value back afterwards."""
    # All modules share this one settings dict, so changing it here changes it everywhere.
    monkeypatch.setitem(settings, "use_mock_data", True)
    # The agreed prices, so these numbers don't change if someone edits pricing in config.yaml.
    monkeypatch.setitem(settings, "pricing", TEST_PRICING)


def close(value):
    """Compare money to 6 decimal places."""
    return pytest.approx(value, abs=1e-6)


def percent(value):
    """Compare a percentage to 3 decimal places."""
    return pytest.approx(value, abs=1e-3)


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
    # Null before 2b on purpose; now the mock billing rows give an actual cost.
    assert cost["actual_cost"] == close(0.03573421)
    assert cost["difference"] == close(0.00359500)
    assert cost["percent_error"] == percent(10.0604)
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
    assert cost["pipeline_run_fee"] == close(0.03)


def test_running_run_is_medium_confidence():
    cost = client.get(f"/api/costs/{RUNNING_RUN}").json()
    assert cost["estimated_cost"] == close(0.04259879)
    assert cost["confidence"] == "Medium"


def test_unknown_run_is_404():
    assert client.get("/api/costs/no-such-run").status_code == 404


def test_no_billing_table_means_export_not_configured(monkeypatch):
    # Mock mode always has mock billing rows, so check the real-mode rule directly (no GCP call).
    monkeypatch.setitem(settings, "use_mock_data", False)
    monkeypatch.setitem(settings, "billing_table", "")
    assert costs.billing_configured() is False


def test_succeeded_run_actual_cost():
    cost = client.get(f"/api/costs/{SUCCEEDED_RUN}").json()
    assert cost["billing_export_configured"] is True
    actual = cost["actual"]
    assert actual["total_cost"] == close(3.530160)
    assert actual["compute_cost"] == close(3.399001)
    assert actual["storage_cost"] == close(0.131159)
    assert actual["network_cost"] == close(0)
    assert actual["accelerator_cost"] == close(0)
    assert actual["currency"] == "INR"
    assert actual["credits"] == close(-3.530160)
    assert actual["billing_period"] == "October 2026"
    assert actual["total_cost_usd"] == close(0.03677681)
    assert cost["actual_cost"] == close(0.03677681)
    assert cost["difference"] == close(0.01118410)
    assert cost["percent_error"] == percent(30.4107)
    names = [task["task_name"] for task in actual["tasks"]]
    assert names == ["load-data", "train-model", "save-model", "Run level"]
    task_costs = [task["actual_cost"] for task in actual["tasks"]]
    assert task_costs == [close(0.224200), close(0.307881), close(0.118416), close(2.879663)]
    assert cost["actual_error"] is None


def test_failed_run_allocation():
    actual = client.get(f"/api/costs/{FAILED_RUN}").json()["actual"]
    assert actual["storage_cost"] == close(0.110980)
    assert actual["compute_cost"] == close(3.319102)
    task_costs = [task["actual_cost"] for task in actual["tasks"]]
    assert task_costs == [close(0.339511), close(0.210909), close(0), close(2.879662)]


def test_running_run_has_no_billing_rows_yet():
    cost = client.get(f"/api/costs/{RUNNING_RUN}").json()
    assert cost["actual"] is None
    assert cost["actual_cost"] is None
    assert cost["difference"] is None
    assert cost["percent_error"] is None
    assert cost["actual_error"] is None
    assert cost["estimated_cost"] == close(0.04259879)


def test_billing_error_does_not_hide_estimate(monkeypatch):
    def broken_billing(run_id, create_time):
        raise Exception("boom")

    monkeypatch.setattr(costs, "load_billing_rows", broken_billing)
    response = client.get(f"/api/costs/{FAILED_RUN}")
    assert response.status_code == 200
    cost = response.json()
    assert cost["estimated_cost"] == close(0.03932921)
    assert cost["actual"] is None
    assert cost["actual_cost"] is None
    assert "boom" in cost["actual_error"]


def test_pipeline_details_now_include_status():
    details = client.get(f"/api/pipelines/{FAILED_RUN}").json()
    assert details["status"] == "FAILED"


def test_cost_trends_daily_and_monthly():
    response = client.get("/api/cost-trends")
    assert response.status_code == 200
    trends = response.json()
    assert trends["billing_export_configured"] is True
    assert trends["currency"] == "INR"
    daily = trends["daily"]
    assert [day["date"] for day in daily] == ["2026-09-15", "2026-09-28", "2026-10-20", "2026-10-21"]
    assert [day["cost"] for day in daily] == [close(3.534327), close(3.538499), close(3.530160), close(3.430082)]
    assert [day["cost_usd"] for day in daily] == [
        close(0.03682022), close(0.03686368), close(0.03677681), close(0.03573421)
    ]
    monthly = trends["monthly"]
    assert [month["month"] for month in monthly] == ["2026-09", "2026-10"]
    assert [month["cost"] for month in monthly] == [close(7.072826), close(6.960242)]
    assert [month["cost_usd"] for month in monthly] == [close(0.07368391), close(0.07251102)]


def test_cost_trends_per_pipeline():
    per_pipeline = client.get("/api/cost-trends").json()["per_pipeline"]
    assert len(per_pipeline) == 1
    assert per_pipeline[0]["pipeline"] == "demo-training"
    assert per_pipeline[0]["runs"] == 4
    assert per_pipeline[0]["cost"] == close(14.033068)
    assert per_pipeline[0]["cost_usd"] == close(0.14619493)


def test_cost_trends_without_billing_table(monkeypatch):
    # Real mode with no billing table: returns empty lists, no Google call happens.
    monkeypatch.setitem(settings, "use_mock_data", False)
    monkeypatch.setitem(settings, "billing_table", "")
    response = client.get("/api/cost-trends")
    assert response.status_code == 200
    trends = response.json()
    assert trends["billing_export_configured"] is False
    assert trends["daily"] == []
    assert trends["monthly"] == []
    assert trends["per_pipeline"] == []


def test_cost_trends_billing_error_is_502(monkeypatch):
    def broken_billing():
        raise Exception("boom")

    monkeypatch.setattr(costs, "load_all_billing_rows", broken_billing)
    response = client.get("/api/cost-trends")
    assert response.status_code == 502
    assert "boom" in response.json()["detail"]
