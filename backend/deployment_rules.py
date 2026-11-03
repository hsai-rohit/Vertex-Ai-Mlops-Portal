"""Module 5: Model Deployment - pure rules (cost maths, traffic split, deploy form checks). No Google calls.

The pricing dict and region are passed in (like costs.py), so the tests can use fixed
agreed values instead of config.yaml. No rounding here: the frontend rounds for display.
The dashboard rows and the cost per endpoint live in deployment_rows.py.
"""

import re

from costs import accelerator_cost_per_hour, compute_cost_per_hour

# Vertex AI's name for "the model being deployed now" in a traffic split.
NEW_MODEL_KEY = "0"

# Vertex endpoint display names may be anything; we keep them like model names so they are easy to type.
ENDPOINT_NAME_PATTERN = r"^[a-z][a-z0-9_-]{0,62}$"
SERVICE_ACCOUNT_PATTERN = r"^[^@\s]+@[a-z0-9-]+\.iam\.gserviceaccount\.com$"
# The GPU counts Vertex AI accepts for one replica.
ALLOWED_ACCELERATOR_COUNTS = (1, 2, 4)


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


def traffic_split_after_undeploy(current_split, deployed_model_ids, removed_id):
    """The endpoint's traffic split once removed_id is undeployed (the reverse of traffic_split_after_deploy).

    Vertex refuses to undeploy a model that still has traffic while other models stay
    (FAILED_PRECONDITION), so the new split for the models that stay is sent with the undeploy.
    """
    if removed_id not in deployed_model_ids:
        raise ValueError(f"Deployed model {removed_id} is not on this endpoint")
    remaining_ids = [model_id for model_id in deployed_model_ids if model_id != removed_id]
    # The last model needs no split.
    if not remaining_ids:
        return {}

    # Vertex leaves 0% models out of the split, so a missing model counts as 0.
    weights = {model_id: current_split.get(model_id, 0) for model_id in remaining_ids}
    # If every model that stays had 0%, they share the traffic equally.
    if sum(weights.values()) == 0:
        weights = {model_id: 1 for model_id in remaining_ids}
    total_weight = sum(weights.values())

    # Whole-number maths on purpose, so float error can't lose a percent.
    new_split = {}
    for model_id, weight in weights.items():
        new_split[model_id] = weight * 100 // total_weight

    # Rounding down can lose a few percent; hand them back 1 at a time, in order.
    leftover = 100 - sum(new_split.values())
    while leftover > 0:
        for model_id in new_split:
            if leftover == 0:
                break
            new_split[model_id] += 1
            leftover -= 1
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
