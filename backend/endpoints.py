"""Module 6: Endpoint Management - routes, mock mode and safety checks.

The rules are in deployment_rules.py, the rows in deployment_rows.py, and the
Vertex AI / Cloud Monitoring calls in vertex_deploy.py. The endpoint list itself
is GET /api/deployments (shared with Module 5).
"""

import re
import sys
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from google.api_core.exceptions import FailedPrecondition, NotFound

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
    except Exception as error:
        # Still "Not available" on screen, but the cause is no longer lost: it goes to the server's terminal.
        print(f"Could not read prediction counts for endpoint {endpoint_id}: {error}", file=sys.stderr)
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


# --- Undeploy a model and delete an endpoint ---

def check_confirmation(confirm_name, endpoint):
    # The dialog asks for this too, but the backend checks it again so a wrong click
    # or a direct API call can't delete anything.
    name = endpoint["displayName"]
    if confirm_name != name:
        raise HTTPException(status_code=400, detail=f"Confirmation: type the endpoint name {name} exactly to confirm")


def find_deployed_model(endpoint, deployed_model_id):
    for deployed in endpoint.get("deployedModels", []):
        if deployed["id"] == deployed_model_id:
            return deployed
    raise HTTPException(
        status_code=404, detail=f"Deployed model {deployed_model_id} is not on endpoint {endpoint['displayName']}"
    )


@router.delete("/api/endpoints/{endpoint_id}/deployed-models/{deployed_model_id}")
def undeploy_model(endpoint_id: str, deployed_model_id: str, confirm_name: str):
    """Starts undeploying one model and returns at once."""
    check_id(endpoint_id, "endpoint")
    check_id(deployed_model_id, "deployed model")
    # Always re-read from Vertex: the browser's copy may be out of date.
    endpoint = load_endpoint(endpoint_id)
    deployed = find_deployed_model(endpoint, deployed_model_id)
    check_confirmation(confirm_name, endpoint)
    ids = [model["id"] for model in endpoint["deployedModels"]]
    split = traffic_split_after_undeploy(endpoint.get("trafficSplit", {}), ids, deployed_model_id)
    if settings["use_mock_data"]:
        operation_id = "mock-operation"  # nothing changes in mock mode
    else:
        try:
            operation_id = vertex_deploy.start_undeploy(endpoint["name"], deployed_model_id, split, settings["region"])
        except FailedPrecondition as error:
            raise HTTPException(status_code=409, detail=f"Vertex AI refused the undeploy: {error}")
        except Exception as error:
            raise HTTPException(status_code=502, detail=f"Start undeploy failed: {error}")
    # The browser polls GET /api/deployments/operations/{endpoint_id}/{operation_id}:
    # undeploy operations have the same name shape as deploy ones.
    return {
        "status": "UNDEPLOYING",
        "endpoint_id": endpoint_id,
        "endpoint_name": endpoint["displayName"],
        "deployed_model_id": deployed_model_id,
        "model_name": deployed["model"].split("/")[-1],
        "model_version": deployed["modelVersionId"],
        "operation_id": operation_id,
        "traffic_split": split,
    }


def check_endpoint_empty(endpoint):
    # Checked before calling Vertex, so the message can name the models that are still there.
    deployed_models = endpoint.get("deployedModels", [])
    if deployed_models:
        names = ", ".join(f"{m['model'].split('/')[-1]} v{m['modelVersionId']}" for m in deployed_models)
        raise HTTPException(
            status_code=409,
            detail=f"Endpoint {endpoint['displayName']} still has {len(deployed_models)} deployed model(s): {names}; "
            "undeploy them first (an undeploy that is still running counts: wait and Refresh)",
        )


@router.delete("/api/endpoints/{endpoint_id}")
def delete_endpoint(endpoint_id: str, confirm_name: str):
    """Deletes an empty endpoint."""
    check_id(endpoint_id, "endpoint")
    endpoint = load_endpoint(endpoint_id)
    check_endpoint_empty(endpoint)
    check_confirmation(confirm_name, endpoint)
    if not settings["use_mock_data"]:
        try:
            vertex_deploy.delete_endpoint(endpoint["name"], settings["region"])
        except FailedPrecondition as error:
            raise HTTPException(status_code=409, detail=f"Vertex AI refused the delete: {error}")
        except Exception as error:
            raise HTTPException(status_code=502, detail=f"Delete endpoint failed: {error}")
    return {"deleted": True, "endpoint_id": endpoint_id, "endpoint_name": endpoint["displayName"]}
