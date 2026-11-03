"""Tests for deployment_rows.py. Expected values worked out by hand and agreed on 3 Nov."""

from datetime import datetime, timezone

import pytest

from deployment_rows import endpoint_costs, endpoint_to_rows, predictions_by_model, seconds_since
# The same agreed prices and money comparison as the cost tests.
from test_deployment_rules import TEST_PREDICTION_PRICING, close


# --- Dashboard rows (endpoints as endpoint.to_dict() gives them: camelCase, unset fields missing) ---

NOW = datetime(2026, 11, 3, 6, 30, tzinfo=timezone.utc)
SERVICE_ACCOUNT = "mlops-pipeline-sa@demo-project.iam.gserviceaccount.com"


def deployed(model_id, model, version, create_time, machine_spec, min_count, max_count, available=None):
    """A deployedModels entry; available=None leaves the status key out, as Vertex sometimes does."""
    entry = {
        "id": model_id,
        "model": f"projects/demo-project/locations/asia-south1/models/{model}",
        "modelVersionId": version,
        "createTime": create_time,
        "serviceAccount": SERVICE_ACCOUNT,
        "dedicatedResources": {"machineSpec": machine_spec, "minReplicaCount": min_count, "maxReplicaCount": max_count},
    }
    if available is not None:
        entry["status"] = {"availableReplicaCount": available}
    return entry


def iris_endpoint(machine_type="e2-standard-2"):
    return {
        "name": "projects/demo-project/locations/asia-south1/endpoints/1111",
        "displayName": "iris-endpoint",
        "createTime": "2026-11-03T05:59:00Z",
        "trafficSplit": {"2001": 100},
        "predictRequestResponseLoggingConfig": {"enabled": True},
        "deployedModels": [
            deployed("2001", "iris-classifier", "1", "2026-11-03T06:00:00Z", {"machineType": machine_type}, 1, 1, available=1),
        ],
    }


CHURN = {
    "name": "projects/demo-project/locations/asia-south1/endpoints/2222",
    "displayName": "churn-endpoint",
    "createTime": "2026-11-03T05:00:00Z",
    "trafficSplit": {"3001": 80, "3002": 20},
    "deployedModels": [
        deployed("3001", "churn-xgb", "2", "2026-11-03T05:30:00.123Z",
                 {"machineType": "n1-standard-4", "acceleratorType": "NVIDIA_TESLA_T4", "acceleratorCount": 1},
                 1, 3, available=2),
        # 9 fractional digits on purpose: to_dict() can write them.
        deployed("3002", "churn-xgb", "1", "2026-11-03T06:00:00.000000000Z", {"machineType": "e2-standard-2"}, 1, 1),
    ],
}

OLD = {
    "name": "projects/demo-project/locations/asia-south1/endpoints/3333",
    "displayName": "old-endpoint",
    "createTime": "2026-10-30T10:00:00Z",
}


def all_rows():
    rows = []
    for endpoint in [iris_endpoint(), CHURN, OLD]:
        rows += endpoint_to_rows(endpoint, TEST_PREDICTION_PRICING, NOW)
    return rows


def test_r1_iris_one_deployed_model():
    rows = endpoint_to_rows(iris_endpoint(), TEST_PREDICTION_PRICING, NOW)
    assert len(rows) == 1
    row = rows[0]
    assert row["endpoint_id"] == "1111"
    assert row["region"] == "asia-south1"
    assert row["model_name"] == "iris-classifier"
    assert row["model_version"] == "1"
    assert row["status"] == "DEPLOYED"
    assert row["replica_count"] == 1
    assert row["traffic_percentage"] == 100
    assert row["request_response_logging"] is True
    assert row["running_seconds"] == close(1800)
    assert row["cost"]["hourly_cost"] == close(0.0925584)
    assert row["cost"]["daily_cost"] == close(2.2214016)
    assert row["cost"]["monthly_cost"] == close(67.567632)
    assert row["cost"]["cost_so_far"] == close(0.0462792)


def test_r2_churn_two_deployed_models():
    first, second = endpoint_to_rows(CHURN, TEST_PREDICTION_PRICING, NOW)
    assert first["deployed_model_id"] == "3001"
    assert first["replica_count"] == 2
    assert first["accelerator_type"] == "NVIDIA_TESLA_T4"
    assert first["accelerator_count"] == 1
    assert first["traffic_percentage"] == 80
    assert first["running_seconds"] == pytest.approx(3599.877, abs=1e-3)
    assert first["cost"]["hourly_cost"] == close(1.412)
    assert first["cost"]["daily_cost"] == close(33.888)
    assert first["cost"]["monthly_cost"] == close(1030.76)
    assert first["cost"]["accelerator_cost_per_hour"] == close(0.896)
    assert first["cost"]["cost_so_far"] == close(1.4119517)

    assert second["deployed_model_id"] == "3002"
    assert second["replica_count"] == 1
    assert second["traffic_percentage"] == 20
    assert second["running_seconds"] == close(1800)
    assert second["cost"]["hourly_cost"] == close(0.0925584)
    assert second["cost"]["cost_so_far"] == close(0.0462792)
    assert second["request_response_logging"] is False


def test_r3_endpoint_with_no_model_is_free():
    rows = endpoint_to_rows(OLD, TEST_PREDICTION_PRICING, NOW)
    assert len(rows) == 1
    row = rows[0]
    assert row["status"] == "NO MODEL DEPLOYED"
    assert row["model_name"] is None
    assert row["replica_count"] == 0
    assert row["running_seconds"] is None
    assert row["cost"]["hourly_cost"] == 0
    assert row["cost"]["monthly_cost"] == 0
    assert row["cost"]["cost_so_far"] == 0
    assert row["cost"]["price_known"] is True
    assert row["create_time"] == "2026-10-30T10:00:00Z"


def test_r4_cost_per_endpoint():
    iris, churn, old = endpoint_costs(all_rows())
    assert churn["endpoint_name"] == "churn-endpoint"
    assert churn["machine_types"] == "n1-standard-4, e2-standard-2"
    assert churn["replica_count"] == 3
    assert churn["hourly_cost"] == close(1.5045584)
    assert churn["daily_cost"] == close(36.1094016)
    assert churn["monthly_cost"] == close(1098.327632)
    assert churn["accelerator_cost_per_hour"] == close(0.896)
    assert churn["cost_so_far"] == close(1.4582309)
    assert churn["running_seconds"] == pytest.approx(3599.877, abs=1e-3)

    assert iris["endpoint_name"] == "iris-endpoint"
    assert iris["hourly_cost"] == close(0.0925584)
    assert iris["cost_so_far"] == close(0.0462792)
    assert iris["replica_count"] == 1

    assert old["endpoint_name"] == "old-endpoint"
    assert old["machine_types"] == "-"
    assert old["replica_count"] == 0
    assert old["hourly_cost"] == 0


def test_r5_unknown_machine_type_has_no_price():
    rows = endpoint_to_rows(iris_endpoint(machine_type="a2-highgpu-1g"), TEST_PREDICTION_PRICING, NOW)
    assert rows[0]["cost"]["price_known"] is False
    assert rows[0]["cost"]["hourly_cost"] is None
    summary = endpoint_costs(rows)[0]
    assert summary["hourly_cost"] is None
    assert summary["monthly_cost"] is None
    assert summary["price_known"] is False


def test_seconds_since_no_time():
    assert seconds_since(None, NOW) is None


# --- Active predictions ---

def test_p1_counts_summed_per_model():
    # 3001 has two series (3+5 and 2); 3002 has a series with no points, so 0.
    series = [
        {"deployed_model_id": "3001", "values": [3, 5]},
        {"deployed_model_id": "3001", "values": [2]},
        {"deployed_model_id": "3002", "values": []},
    ]
    assert predictions_by_model(series) == {"3001": 10, "3002": 0}
