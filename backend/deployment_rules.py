"""Module 5: Model Deployment - pure rules (cost maths, traffic split; form checks and dashboard rows follow in the next piece). No Google calls.

The pricing dict is passed in (like costs.py), so the tests can use fixed agreed
prices instead of config.yaml. No rounding here: the frontend rounds for display.
"""

from costs import accelerator_cost_per_hour, compute_cost_per_hour

# Vertex AI's name for "the model being deployed now" in a traffic split.
NEW_MODEL_KEY = "0"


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
