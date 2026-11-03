"""Module 5: Model Deployment - pure rules (cost maths, traffic split, deploy form checks, dashboard rows). No Google calls.

The pricing dict and region are passed in (like costs.py), so the tests can use fixed
agreed values instead of config.yaml. No rounding here: the frontend rounds for display.
"""

import re
from datetime import datetime

from costs import accelerator_cost_per_hour, compute_cost_per_hour

# Vertex AI's name for "the model being deployed now" in a traffic split.
NEW_MODEL_KEY = "0"

# Vertex endpoint display names may be anything; we keep them like model names so they are easy to type.
ENDPOINT_NAME_PATTERN = r"^[a-z][a-z0-9_-]{0,62}$"
SERVICE_ACCOUNT_PATTERN = r"^[^@\s]+@[a-z0-9-]+\.iam\.gserviceaccount\.com$"
# The GPU counts Vertex AI accepts for one replica.
ALLOWED_ACCELERATOR_COUNTS = (1, 2, 4)

# The cost fields that are added up per endpoint.
MONEY_FIELDS = ["hourly_cost", "daily_cost", "monthly_cost", "accelerator_cost_per_hour", "cost_so_far"]


def deployment_cost(machine_type, accelerator_type, accelerator_count, replica_count, running_seconds, pricing):
    """Hourly, daily, monthly and so-far cost of one deployed model."""
    # The prediction table has the same shape as the training one, so costs.py's helpers work on it.
    machine_hour = compute_cost_per_hour(machine_type, pricing)
    gpu_hour = accelerator_cost_per_hour(accelerator_type, accelerator_count, pricing)

    # An unknown price is shown as "not available", never as 0.
    if machine_hour is None or gpu_hour is None:
        return {
            "hourly_cost": None,
            "daily_cost": None,
            "monthly_cost": None,
            "accelerator_cost_per_hour": None,
            "cost_so_far": None,
            "price_known": False,
        }

    # Vertex bills every replica, for as long as the model is deployed (even with no traffic).
    hourly_cost = (machine_hour + gpu_hour) * replica_count
    cost_so_far = None
    if running_seconds is not None:
        cost_so_far = hourly_cost * running_seconds / 3600
    return {
        "hourly_cost": hourly_cost,
        "daily_cost": hourly_cost * 24,
        "monthly_cost": hourly_cost * pricing["hours_per_month"],
        "accelerator_cost_per_hour": gpu_hour * replica_count,
        "cost_so_far": cost_so_far,
        "price_known": True,
    }


def traffic_split_after_deploy(current_split, new_percentage):
    """The endpoint's traffic split once the new model (key "0") gets new_percentage."""
    # A lone model can't get less than 100%: the rest of the traffic would have nowhere to go.
    if not current_split and new_percentage < 100:
        raise ValueError("This endpoint has no deployed models yet, so the new model must get 100% of the traffic")

    # Same rule as the Vertex SDK's Endpoint._allocate_traffic: the old models keep
    # their share of what is left, rounded down.
    remaining = 100 - new_percentage
    new_split = {}
    for model_id, percent in current_split.items():
        new_split[model_id] = int(percent / 100 * remaining)

    # Rounding down can lose a few percent; hand them back 1 at a time, in order.
    leftover = remaining - sum(new_split.values())
    while leftover > 0:
        for model_id in new_split:
            if leftover == 0:
                break
            new_split[model_id] += 1
            leftover -= 1

    # With nothing left, the old models are left out (Vertex gives unlisted models 0%).
    if remaining == 0:
        new_split = {}
    new_split[NEW_MODEL_KEY] = new_percentage
    return new_split


# --- Deploy form checks ---

def check_deploy_form(form, pricing, region):
    """Raise ValueError with the first problem in the deploy form; return None if it is fine."""
    if not form["model_name"] or not form["version_id"]:
        raise ValueError("Model and Version: choose a registered model and version")
    if not re.fullmatch(ENDPOINT_NAME_PATTERN, form["endpoint_name"]):
        raise ValueError(
            "Endpoint Name: use lowercase letters, digits, - and _, starting with a letter (at most 63 characters)"
        )
    # Our models are registered in one region, and Vertex can't deploy across regions.
    if form["region"] != region:
        raise ValueError(
            f"Region: models are registered in {region}, and Vertex AI deploys a model only to an endpoint in the model's own region"
        )
    # Only priced machines are allowed, so every deployment has a known cost.
    machine_type = form["machine_type"]
    if machine_type not in pricing["machine_types"]:
        raise ValueError(
            f"Machine Type: {machine_type} has no price in prediction_pricing (config.yaml); choose one of "
            + ", ".join(pricing["machine_types"])
        )
    check_replicas(form)
    check_accelerator(form, pricing)
    if not 0 <= form["traffic_percentage"] <= 100:
        raise ValueError("Traffic Split must be between 0 and 100 %")
    service_account = form["service_account"]
    if service_account and not re.fullmatch(SERVICE_ACCOUNT_PATTERN, service_account):
        raise ValueError(
            "Service Account: use a service account email (...@....iam.gserviceaccount.com), or leave it empty for Vertex AI's default"
        )


def check_replicas(form):
    """Replica counts and autoscaling settings of the deploy form."""
    min_count, max_count = form["min_replica_count"], form["max_replica_count"]
    if min_count < 1:
        raise ValueError("Min Replica Count must be at least 1 (Vertex AI keeps at least one replica running)")
    if not form["autoscaling"]:
        if max_count != min_count:
            raise ValueError("With Autoscaling off, Max Replica Count must equal Min Replica Count")
        # Without autoscaling the CPU target is never used, so it isn't checked.
        return
    if max_count <= min_count:
        raise ValueError("With Autoscaling on, Max Replica Count must be greater than Min Replica Count")
    if not 1 <= form["target_cpu_utilization"] <= 100:
        raise ValueError("Target CPU utilization must be between 1 and 100 %")


def check_accelerator(form, pricing):
    """Accelerator (GPU) type and count of the deploy form."""
    accelerator_type = form["accelerator_type"]
    if not accelerator_type:
        if form["accelerator_count"] != 0:
            raise ValueError("Accelerator Count must be 0 when no accelerator is chosen")
        return
    if accelerator_type not in pricing["accelerator_hour"]:
        raise ValueError(
            f"Accelerator Type: {accelerator_type} has no price in prediction_pricing (config.yaml); choose one of "
            + ", ".join(pricing["accelerator_hour"]) + " or none"
        )
    # E2 machines can't take GPUs; of our priced machines only N1 can.
    if not form["machine_type"].startswith("n1-"):
        raise ValueError("Accelerators can only be attached to N1 machine types (e.g. n1-standard-4)")
    if form["accelerator_count"] not in ALLOWED_ACCELERATOR_COUNTS:
        raise ValueError("Accelerator Count must be 1, 2 or 4")


# --- Dashboard rows (input: a Vertex endpoint as endpoint.to_dict() gives it) ---

def seconds_since(time_text, now):
    """Seconds from an RFC 3339 time (e.g. "2026-11-03T06:00:00Z") to now; None if there is no time."""
    if time_text is None:
        return None
    # to_dict() writes 0, 3, 6 or 9 fractional digits; Python 3.11's fromisoformat
    # reads all of them (it keeps 6, which is plenty for a cost).
    return (now - datetime.fromisoformat(time_text)).total_seconds()


def free_cost():
    """Cost of an endpoint with no model deployed: Vertex only bills deployed models."""
    cost = {field: 0 for field in MONEY_FIELDS}
    cost["price_known"] = True
    return cost


def endpoint_to_rows(endpoint, pricing, now):
    """One dashboard row per model deployed on the endpoint, in Vertex's order."""
    # The name looks like projects/<p>/locations/<region>/endpoints/<id>.
    name_parts = endpoint["name"].split("/")
    # to_dict() leaves out fields that are not set, e.g. logging that was never turned on.
    logging_config = endpoint.get("predictRequestResponseLoggingConfig", {})
    endpoint_info = {
        "endpoint_name": endpoint["displayName"],
        "endpoint_id": name_parts[-1],
        "region": name_parts[3],
        "request_response_logging": bool(logging_config.get("enabled", False)),
    }
    deployed_models = endpoint.get("deployedModels", [])
    if not deployed_models:
        return [empty_endpoint_row(endpoint_info, endpoint["createTime"])]
    traffic_split = endpoint.get("trafficSplit", {})
    rows = []
    for deployed in deployed_models:
        traffic_percentage = traffic_split.get(deployed["id"], 0)
        rows.append(deployed_model_row(endpoint_info, deployed, traffic_percentage, pricing, now))
    return rows


def deployed_model_row(endpoint_info, deployed, traffic_percentage, pricing, now):
    """Dashboard row of one deployed model, with its cost."""
    resources = deployed["dedicatedResources"]
    machine = resources["machineSpec"]
    min_count = resources["minReplicaCount"]
    # Vertex may not report available replicas; the minimum is what is always running.
    available = deployed.get("status", {}).get("availableReplicaCount", 0)
    replica_count = available if available > 0 else min_count
    accelerator_type = machine.get("acceleratorType")
    accelerator_count = machine.get("acceleratorCount", 0)
    running_seconds = seconds_since(deployed["createTime"], now)
    return {
        **endpoint_info,
        "deployed_model_id": deployed["id"],
        "model_name": deployed["model"].split("/")[-1],
        "model_version": deployed["modelVersionId"],
        "status": "DEPLOYED",
        "machine_type": machine["machineType"],
        "accelerator_type": accelerator_type,
        "accelerator_count": accelerator_count,
        "min_replica_count": min_count,
        "max_replica_count": resources["maxReplicaCount"],
        "replica_count": replica_count,
        "traffic_percentage": traffic_percentage,
        "service_account": deployed.get("serviceAccount"),
        "create_time": deployed["createTime"],
        "running_seconds": running_seconds,
        "cost": deployment_cost(
            machine["machineType"], accelerator_type, accelerator_count, replica_count, running_seconds, pricing
        ),
    }


def empty_endpoint_row(endpoint_info, create_time):
    """Dashboard row of an endpoint that has no model deployed (it costs nothing)."""
    return {
        **endpoint_info,
        "deployed_model_id": None,
        "model_name": None,
        "model_version": None,
        "status": "NO MODEL DEPLOYED",
        "machine_type": None,
        "accelerator_type": None,
        "accelerator_count": 0,
        "min_replica_count": 0,
        "max_replica_count": 0,
        "replica_count": 0,
        "traffic_percentage": 0,
        "service_account": None,
        "create_time": create_time,
        "running_seconds": None,
        "cost": free_cost(),
    }


# --- Cost per endpoint (the PRD's "for every deployed endpoint") ---

def add_or_none(total, value):
    """A sum that stays None once any part is None: an unknown price can't be added up."""
    if total is None or value is None:
        return None
    return total + value


def add_row_to_endpoint(entry, row):
    """Add one dashboard row's machine, replicas and cost to its endpoint's totals."""
    if row["machine_type"] and row["machine_type"] not in entry["machine_types"]:
        entry["machine_types"].append(row["machine_type"])
    entry["replica_count"] += row["replica_count"]
    for field in MONEY_FIELDS:
        entry[field] = add_or_none(entry[field], row["cost"][field])
    entry["price_known"] = entry["price_known"] and row["cost"]["price_known"]
    # The endpoint has been costing money since its oldest model was deployed.
    if row["running_seconds"] is not None:
        if entry["running_seconds"] is None or row["running_seconds"] > entry["running_seconds"]:
            entry["running_seconds"] = row["running_seconds"]


def endpoint_costs(rows):
    """One cost summary per endpoint, in the order the endpoints first appear in rows."""
    endpoints = {}
    for row in rows:
        endpoint_id = row["endpoint_id"]
        if endpoint_id not in endpoints:
            endpoints[endpoint_id] = {
                "endpoint_name": row["endpoint_name"],
                "endpoint_id": endpoint_id,
                "machine_types": [],
                "replica_count": 0,
                **{field: 0 for field in MONEY_FIELDS},
                "running_seconds": None,
                "price_known": True,
            }
        add_row_to_endpoint(endpoints[endpoint_id], row)
    summaries = []
    for entry in endpoints.values():
        entry["machine_types"] = ", ".join(entry["machine_types"]) or "-"
        summaries.append(entry)
    return summaries
