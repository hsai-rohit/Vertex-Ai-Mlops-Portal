"""Module 5: Model Deployment - routes, mock mode and the error message of each step.

The rules are in deployment_rules.py, the dashboard rows in deployment_rows.py,
and the Vertex AI calls in vertex_deploy.py.
"""

import re
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from config import load_mock_data, settings
from deployment_rows import endpoint_costs, endpoint_to_rows
from deployment_rules import ALLOWED_ACCELERATOR_COUNTS, check_deploy_form, deployment_cost, traffic_split_after_deploy
import vertex_deploy

router = APIRouter()


class DeployRequest(BaseModel):
    """The deploy form. Pydantic checks the types, so e.g. a text replica count gets a 422."""
    model_name: str
    version_id: str
    endpoint_name: str
    region: str
    machine_type: str
    min_replica_count: int
    max_replica_count: int
    autoscaling: bool
    target_cpu_utilization: int = 60
    accelerator_type: str = ""
    accelerator_count: int = 0
    traffic_percentage: int
    service_account: str = ""
    log_requests: bool = False


@router.get("/api/deployments/options")
def deployment_options():
    """Choices for the deploy form: models and versions, priced machines, accelerators."""
    pricing = settings["prediction_pricing"]
    try:
        if settings["use_mock_data"]:
            models = load_mock_data("model_versions")
        else:
            models = vertex_deploy.model_versions(settings["project_id"], settings["region"])
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Could not list models from Vertex AI Model Registry: {error}")
    machine_types = []
    for name in pricing["machine_types"]:
        machine_types.append({"name": name, "hourly_cost": deployment_cost(name, "", 0, 1, None, pricing)["hourly_cost"]})
    return {
        "region": settings["region"],
        "currency": pricing["currency"],
        "default_service_account": settings["pipeline_service_account"],
        "machine_types": machine_types,
        "accelerator_types": list(pricing["accelerator_hour"]),
        "accelerator_counts": list(ALLOWED_ACCELERATOR_COUNTS),
        "logging_dataset": settings["endpoint_logs_dataset"],
        "models": models,
    }


@router.get("/api/deployments")
def list_deployments():
    """One row per deployed model (or empty endpoint), and the cost per endpoint."""
    try:
        if settings["use_mock_data"]:
            endpoints = load_mock_data("deployments")
        else:
            endpoints = vertex_deploy.endpoint_dicts(settings["project_id"], settings["region"])
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Could not list endpoints from Vertex AI: {error}")
    now = datetime.now(timezone.utc)
    rows = []
    for endpoint in endpoints:
        rows += endpoint_to_rows(endpoint, settings["prediction_pricing"], now)
    return {
        "region": settings["region"],
        "currency": settings["prediction_pricing"]["currency"],
        "deployments": rows,
        "endpoint_costs": endpoint_costs(rows),
    }


def version_missing(form):
    return HTTPException(
        status_code=400,
        detail=f"Model and Version: {form['model_name']} version {form['version_id']} is not in the Model Registry",
    )


def check_endpoint_count(matches, form):
    if len(matches) > 1:
        raise HTTPException(
            status_code=400,
            detail=f"Endpoint Name: {len(matches)} endpoints are called {form['endpoint_name']}; use another name",
        )


def split_after_deploy(current_split, form):
    """The traffic split to send; worked out before anything is created, so a bad split creates nothing."""
    try:
        return traffic_split_after_deploy(current_split, form["traffic_percentage"])
    except ValueError as error:
        raise HTTPException(status_code=400, detail=f"Traffic Split: {error}")


def deploy_response(form, endpoint_id, created, operation_id, split, logging):
    return {
        "status": "DEPLOYING",
        "model_name": form["model_name"],
        "version_id": form["version_id"],
        "endpoint_name": form["endpoint_name"],
        "endpoint_id": endpoint_id,
        "endpoint_created": created,
        "operation_id": operation_id,
        "traffic_split": split,
        "request_response_logging": logging,
    }


def mock_deployment(form):
    # Same checks as real mode, on mock_data.json; nothing is created.
    versions = []
    for model in load_mock_data("model_versions"):
        if model["model_name"] == form["model_name"]:
            versions = [version["version_id"] for version in model["versions"]]
    if form["version_id"] not in versions:
        raise version_missing(form)
    matches = [e for e in load_mock_data("deployments") if e["displayName"] == form["endpoint_name"]]
    check_endpoint_count(matches, form)
    if not matches:
        split = split_after_deploy({}, form)
        return deploy_response(form, "mock-new-endpoint", True, "mock-operation", split, form["log_requests"])
    endpoint = matches[0]
    split = split_after_deploy(endpoint.get("trafficSplit", {}), form)
    logging = endpoint.get("predictRequestResponseLoggingConfig", {}).get("enabled", False)
    return deploy_response(form, endpoint["name"].split("/")[-1], False, "mock-operation", split, logging)


def existing_endpoint(form):
    """(endpoint, its traffic split, its logging setting); (None, {}, form's setting) for a new endpoint."""
    project_id, region = settings["project_id"], settings["region"]
    try:
        if not vertex_deploy.model_version_exists(project_id, region, form["model_name"], form["version_id"]):
            raise version_missing(form)
        matches = vertex_deploy.endpoints_called(project_id, region, form["endpoint_name"])
        check_endpoint_count(matches, form)
        if not matches:
            return None, {}, form["log_requests"]
        endpoint = matches[0]
        # An existing endpoint keeps its own logging setting.
        return endpoint, endpoint.traffic_split, endpoint.gca_resource.predict_request_response_logging_config.enabled
    except HTTPException:
        raise  # our own 400s from above, passed on unchanged
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Could not read the model or endpoint from Vertex AI: {error}")


def real_deployment(form):
    project_id, region = settings["project_id"], settings["region"]
    endpoint, current_split, logging = existing_endpoint(form)
    split = split_after_deploy(current_split, form)
    created = endpoint is None
    if created:
        try:
            endpoint = vertex_deploy.create_endpoint(
                project_id, region, form["endpoint_name"], form["log_requests"], settings["endpoint_logs_dataset"]
            )
        except Exception as error:
            raise HTTPException(status_code=502, detail=f"Create endpoint failed: {error}")
    try:
        deployed_model = vertex_deploy.build_deployed_model(form, project_id, region)
        operation_id = vertex_deploy.start_deploy(endpoint.resource_name, deployed_model, split, region)
    except Exception as error:
        note = f" (endpoint {endpoint.display_name} was created and is empty; an empty endpoint costs nothing)" if created else ""
        raise HTTPException(status_code=502, detail=f"Start deployment failed{note}: {error}")
    return deploy_response(form, endpoint.name, created, operation_id, split, logging)


@router.post("/api/deployments")
def start_deployment(request: DeployRequest):
    """Starts a deployment and returns at once. Plain def: FastAPI runs it in a thread."""
    form = request.model_dump()
    try:
        check_deploy_form(form, settings["prediction_pricing"], settings["region"])
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    if settings["use_mock_data"]:
        return mock_deployment(form)
    return real_deployment(form)


@router.get("/api/deployments/operations/{endpoint_id}/{operation_id}")
def deployment_status(endpoint_id: str, operation_id: str):
    """Whether a started deployment has finished, and Google's error if it failed."""
    if settings["use_mock_data"]:
        return {"done": True, "error": None}
    # The IDs go into a resource name, so only plain digits are allowed.
    if not re.fullmatch(r"[0-9]+", endpoint_id) or not re.fullmatch(r"[0-9]+", operation_id):
        raise HTTPException(status_code=400, detail="Not a valid endpoint or operation ID")
    try:
        return vertex_deploy.operation_status(settings["project_id"], settings["region"], endpoint_id, operation_id)
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Could not read the deployment status: {error}")
