"""Module 5: Model Deployment - one Vertex endpoint (endpoint.to_dict()) -> dashboard rows, and the cost per endpoint. Pure, no Google calls."""

from datetime import datetime

from deployment_rules import deployment_cost

# The cost fields that are added up per endpoint.
MONEY_FIELDS = ["hourly_cost", "daily_cost", "monthly_cost", "accelerator_cost_per_hour", "cost_so_far"]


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


# --- Active predictions (Cloud Monitoring) ---

def predictions_by_model(series):
    """Total prediction count per deployed model, summed over all its Monitoring time series."""
    # A model with no series at all is simply missing: the caller decides, because a
    # failed Monitoring read is shown as "Not available", not 0.
    totals = {}
    for one_series in series:
        model_id = one_series["deployed_model_id"]
        totals[model_id] = totals.get(model_id, 0) + sum(one_series["values"])
    return totals
