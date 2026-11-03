"""Module 6: Endpoint Management - routes, mock mode and safety checks.

The rules are in deployment_rules.py, the rows in deployment_rows.py, and the
Vertex AI / Cloud Monitoring calls in vertex_deploy.py. The endpoint list itself
is GET /api/deployments (shared with Module 5).
"""

import re
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from google.api_core.exceptions import NotFound

from config import load_mock_data, settings
from deployment_rows import endpoint_costs, endpoint_to_rows, predictions_by_model
from deployment_rules import traffic_split_after_undeploy
import vertex_deploy

router = APIRouter()

# Active predictions are counted over the last hour.
PREDICTION_WINDOW_MINUTES = 60


def check_id(value, what):
    # IDs go into resource names, so only plain digits are allowed.
    if not re.fullmatch(r"[0-9]+", value):
        raise HTTPException(status_code=400, detail=f"Not a valid {what} ID")


def load_endpoint(endpoint_id):
    """The endpoint as endpoint.to_dict() gives it; 404 if there is no such endpoint."""
    not_found = HTTPException(status_code=404, detail=f"Endpoint not found: {endpoint_id}")
    if settings["use_mock_data"]:
        for endpoint in load_mock_data("deployments"):
            if endpoint["name"].endswith(f"/{endpoint_id}"):
                return endpoint
        raise not_found
    try:
        return vertex_deploy.endpoint_dict(settings["project_id"], settings["region"], endpoint_id)
    except NotFound:
        raise not_found
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Could not read the endpoint from Vertex AI: {error}")


def load_prediction_counts(endpoint_id):
    """{deployed_model_id: count}, or None if Monitoring can't be read."""
    # The PRD asks for active predictions "if available", so a failure is shown as
    # "Not available" instead of breaking the whole details view.
    try:
        if settings["use_mock_data"]:
            return load_mock_data("prediction_counts")
        series = vertex_deploy.prediction_series(
            settings["project_id"], settings["region"], endpoint_id, PREDICTION_WINDOW_MINUTES
        )
        return predictions_by_model(series)
    except Exception:
        return None


def endpoint_details(endpoint, counts, pricing, now):
    """Everything the endpoint details view shows. Pure: endpoint, counts and prices are passed in."""
    rows = endpoint_to_rows(endpoint, pricing, now)
    # An empty endpoint gives one row with no deployed model.
    deployed_models = [row for row in rows if row["deployed_model_id"] is not None]
    traffic_split = endpoint.get("trafficSplit", {})
    ids = [row["deployed_model_id"] for row in deployed_models]
    for row in deployed_models:
        model_id = row["deployed_model_id"]
        row["active_predictions"] = None if counts is None else counts.get(model_id, 0)
        # Shown before undeploying, so the user sees where the traffic will go.
        row["split_after_undeploy"] = traffic_split_after_undeploy(traffic_split, ids, model_id)
    first = rows[0]
    return {
        "endpoint_name": first["endpoint_name"],
        "endpoint_id": first["endpoint_id"],
        "region": first["region"],
        "create_time": endpoint["createTime"],
        "request_response_logging": first["request_response_logging"],
        "traffic_split": traffic_split,
        "deployed_models": deployed_models,
        # Vertex refuses to delete an endpoint that still has models deployed.
        "can_delete": not deployed_models,
        "predictions_available": counts is not None,
        "prediction_window_minutes": PREDICTION_WINDOW_MINUTES,
        "cost": endpoint_costs(rows)[0],
    }


@router.get("/api/endpoints/{endpoint_id}")
def get_endpoint(endpoint_id: str):
    """One endpoint with its deployed models, active predictions and cost."""
    check_id(endpoint_id, "endpoint")
    endpoint = load_endpoint(endpoint_id)
    counts = load_prediction_counts(endpoint_id)
    return endpoint_details(endpoint, counts, settings["prediction_pricing"], datetime.now(timezone.utc))
