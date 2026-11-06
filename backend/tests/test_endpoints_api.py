"""Mock-mode tests for the /api/endpoints routes. No Google Cloud calls.

Expected values were worked out by hand from mock_data.json and agreed on 3 Nov.
"""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

import endpoints
from config import load_mock_data, settings
from endpoints import endpoint_details
from main import app
from test_deployment_rules import TEST_PREDICTION_PRICING

client = TestClient(app)


@pytest.fixture(autouse=True)
def mock_mode(monkeypatch):
    """Switch on mock mode for every test; monkeypatch puts the old value back afterwards."""
    monkeypatch.setitem(settings, "use_mock_data", True)


def test_e1_one_model_endpoint():
    response = client.get("/api/endpoints/1111")
    assert response.status_code == 200
    body = response.json()
    assert len(body["deployed_models"]) == 1
    model = body["deployed_models"][0]
    assert model["deployed_model_id"] == "2001"
    assert model["model_name"] == "iris-classifier"
    assert model["model_version"] == "1"
    assert model["traffic_percentage"] == 100
    assert model["active_predictions"] == 14
    # The last model needs no split.
    assert model["split_after_undeploy"] == {}
    assert body["can_delete"] is False
    assert body["predictions_available"] is True


def test_e2_two_models_split_after_undeploy():
    models = client.get("/api/endpoints/2222").json()["deployed_models"]
    assert models[0]["split_after_undeploy"] == {"3002": 100}
    assert models[1]["split_after_undeploy"] == {"3001": 100}
    assert models[0]["active_predictions"] == 120
    assert models[1]["active_predictions"] == 0


def test_e3_empty_endpoint_can_be_deleted():
    body = client.get("/api/endpoints/3333").json()
    assert body["deployed_models"] == []
    assert body["can_delete"] is True


def test_e4_unknown_endpoint():
    assert client.get("/api/endpoints/9999").status_code == 404


def test_e11_id_must_be_digits():
    assert client.get("/api/endpoints/abc").status_code == 400


def test_details_without_prediction_counts():
    # A failed Monitoring read (counts None) is "Not available", never 0.
    endpoint = load_mock_data("deployments")[1]
    details = endpoint_details(endpoint, None, TEST_PREDICTION_PRICING, datetime(2026, 11, 3, 6, 30, tzinfo=timezone.utc))
    assert [model["active_predictions"] for model in details["deployed_models"]] == [None, None]
    assert details["predictions_available"] is False


# --- Undeploy and delete (mock mode: nothing changes) ---

def undeploy(model_id, confirm_name):
    return client.delete(f"/api/endpoints/2222/deployed-models/{model_id}", params={"confirm_name": confirm_name})


def test_e5_undeploy_sends_new_split():
    response = undeploy("3002", "churn-endpoint")
    assert response.status_code == 200
    body = response.json()
    assert body["operation_id"] == "mock-operation"
    assert body["traffic_split"] == {"3001": 100}
    assert body["model_name"] == "churn-xgb"
    assert body["model_version"] == "1"


def test_e6_undeploy_name_is_case_sensitive():
    assert undeploy("3002", "Churn-endpoint").status_code == 400


def test_e7_undeploy_unknown_model():
    assert undeploy("9999", "churn-endpoint").status_code == 404


def test_e8_delete_refused_while_models_deployed():
    response = client.delete("/api/endpoints/1111", params={"confirm_name": "iris-endpoint"})
    assert response.status_code == 409
    assert "still has 1 deployed model(s): iris-classifier v1" in response.json()["detail"]


def test_e9_delete_empty_endpoint():
    response = client.delete("/api/endpoints/3333", params={"confirm_name": "old-endpoint"})
    assert response.status_code == 200
    assert response.json() == {"deleted": True, "endpoint_id": "3333", "endpoint_name": "old-endpoint"}


def test_e10_delete_wrong_name():
    assert client.delete("/api/endpoints/3333", params={"confirm_name": "wrong"}).status_code == 400


def test_e12_undeploy_id_must_be_digits():
    assert undeploy("abc", "churn-endpoint").status_code == 400


def test_e13_delete_needs_confirm_name():
    # FastAPI: confirm_name is a required query parameter.
    assert client.delete("/api/endpoints/3333").status_code == 422


def test_monitoring_error_gives_none_and_is_printed(monkeypatch, capsys):
    # Real mode with a broken Cloud Monitoring read: the screen shows "Not available", the terminal shows why.
    def broken(project_id, region, endpoint_id, minutes):
        raise RuntimeError("monitoring is down")

    monkeypatch.setitem(settings, "use_mock_data", False)
    monkeypatch.setattr(endpoints.vertex_deploy, "prediction_series", broken)
    assert endpoints.load_prediction_counts("1111") is None
    assert "monitoring is down" in capsys.readouterr().err
