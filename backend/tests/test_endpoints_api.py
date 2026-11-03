"""Mock-mode tests for the /api/endpoints routes. No Google Cloud calls.

Expected values were worked out by hand from mock_data.json and agreed on 3 Nov.
"""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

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
