"""Mock-mode tests for the /api/deployments routes. No Google Cloud calls.

Expected values were worked out by hand from mock_data.json and agreed on 3 Nov.
"""

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def mock_mode(monkeypatch):
    """Switch on mock mode for every test; monkeypatch puts the old value back afterwards."""
    monkeypatch.setitem(settings, "use_mock_data", True)


def close(value):
    """Compare money to 6 decimal places."""
    return pytest.approx(value, abs=1e-6)


def valid_body(**changes):
    body = {"model_name": "lgbm-iris", "version_id": "1", "endpoint_name": "new-endpoint", "region": settings["region"],
            "machine_type": "e2-standard-2", "min_replica_count": 1, "max_replica_count": 1, "autoscaling": False,
            "target_cpu_utilization": 60, "accelerator_type": "", "accelerator_count": 0, "traffic_percentage": 100,
            "service_account": settings["pipeline_service_account"], "log_requests": True}
    body.update(changes)
    return body


def deploy(**changes):
    return client.post("/api/deployments", json=valid_body(**changes))


def test_a1_list_deployments_with_cost():
    response = client.get("/api/deployments")
    assert response.status_code == 200
    data = response.json()
    assert data["currency"] == "USD"
    rows = data["deployments"]
    assert [row["endpoint_name"] for row in rows] == ["iris-endpoint", "churn-endpoint", "churn-endpoint", "old-endpoint"]
    assert rows[3]["status"] == "NO MODEL DEPLOYED"
    iris, churn, old = data["endpoint_costs"]
    assert churn["hourly_cost"] == close(1.5045584)
    assert churn["daily_cost"] == close(36.1094016)
    assert churn["monthly_cost"] == close(1098.327632)
    assert churn["accelerator_cost_per_hour"] == close(0.896)
    assert churn["replica_count"] == 3
    assert iris["hourly_cost"] == close(0.0925584)
    assert old["endpoint_name"] == "old-endpoint"


def test_a2_deploy_form_options():
    response = client.get("/api/deployments/options")
    assert response.status_code == 200
    data = response.json()
    assert data["region"] == settings["region"]
    machines = data["machine_types"]
    assert [machine["name"] for machine in machines] == ["e2-standard-2", "e2-standard-4", "n1-standard-2", "n1-standard-4"]
    for machine, hourly in zip(machines, [0.0925584, 0.1851168, 0.129, 0.258]):
        assert machine["hourly_cost"] == close(hourly)
    assert data["accelerator_types"] == ["NVIDIA_TESLA_T4"]
    assert data["accelerator_counts"] == [1, 2, 4]
    assert len(data["models"]) == 3
    iris = [model for model in data["models"] if model["model_name"] == "iris-classifier"][0]
    assert [version["version_id"] for version in iris["versions"]] == ["1", "2"]
    assert data["default_service_account"] == settings["pipeline_service_account"]
    assert data["logging_dataset"] == "endpoint_logs"


def test_a3_deploy_to_new_endpoint():
    response = deploy()
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "DEPLOYING"
    assert data["endpoint_created"] is True
    assert data["endpoint_id"] == "mock-new-endpoint"
    assert data["operation_id"] == "mock-operation"
    assert data["traffic_split"] == {"0": 100}
    assert data["request_response_logging"] is True


def test_a4_deploy_to_existing_endpoint_shares_traffic():
    response = deploy(endpoint_name="churn-endpoint", model_name="churn-xgb", version_id="1", traffic_percentage=50)
    assert response.status_code == 200
    data = response.json()
    assert data["endpoint_created"] is False
    assert data["endpoint_id"] == "2222"
    assert data["traffic_split"] == {"3001": 40, "3002": 10, "0": 50}
    # The endpoint's own setting, although the body asks for logging.
    assert data["request_response_logging"] is False


def test_a5_new_endpoint_needs_100_percent():
    response = deploy(traffic_percentage=50)
    assert response.status_code == 400
    assert "no deployed models yet" in response.json()["detail"]


def test_a6_unknown_version():
    response = deploy(version_id="9")
    assert response.status_code == 400
    assert "lgbm-iris version 9 is not in the Model Registry" in response.json()["detail"]


def test_a7_machine_without_price():
    response = deploy(machine_type="a2-highgpu-1g")
    assert response.status_code == 400
    assert "has no price" in response.json()["detail"]


def test_a8_operation_status():
    response = client.get("/api/deployments/operations/2222/mock-operation")
    assert response.status_code == 200
    assert response.json() == {"done": True, "error": None}


def test_a9_text_replica_count_is_422():
    assert deploy(min_replica_count="abc").status_code == 422


def test_a10_existing_empty_endpoint():
    response = deploy(endpoint_name="old-endpoint", traffic_percentage=50)
    assert response.status_code == 400
    assert "no deployed models yet" in response.json()["detail"]
    response = deploy(endpoint_name="old-endpoint", traffic_percentage=100)
    assert response.status_code == 200
    data = response.json()
    assert data["endpoint_created"] is False
    assert data["endpoint_id"] == "3333"
    assert data["traffic_split"] == {"0": 100}
