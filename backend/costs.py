"""Module 2 (Approach 2): estimate a pipeline run's cost from the pricing table.

The estimate functions get the pricing dict as an argument, so the tests can
use fixed agreed prices instead of config.yaml. Only the route at the bottom
reads settings. No rounding here: the frontend rounds for display.
"""

from fastapi import APIRouter

from config import settings
import pipelines

router = APIRouter()

# A run in one of these states will not grow any more, so its cost is final.
FINISHED_STATUSES = ["SUCCEEDED", "FAILED", "CANCELLED"]


def zero_cost():
    """Cost of a step that never ran (or a starting point for adding up)."""
    return {"compute_cost": 0, "accelerator_cost": 0, "storage_cost": 0, "total_cost": 0}


def compute_cost_per_hour(machine_type, pricing):
    """Hourly price of a machine type, or None if it isn't in the table."""
    machine = pricing["machine_types"].get(machine_type)
    if machine is None:
        return None
    return machine["vcpus"] * machine["vcpu_hour"] + machine["memory_gb"] * machine["memory_gb_hour"]


def accelerator_cost_per_hour(accelerator_type, accelerator_count, pricing):
    """Hourly price of a step's GPUs: 0 if it has none, None if the type isn't in the table."""
    if not accelerator_type or not accelerator_count:
        return 0
    gpu_hour = pricing["accelerator_hour"].get(accelerator_type)
    if gpu_hour is None:
        return None
    return accelerator_count * gpu_hour


def storage_cost_per_hour(pricing):
    """Hourly price of the boot disk Vertex gives every step."""
    disk = pricing["default_disk"]
    return disk["size_gb"] * pricing["disk_gb_hour"][disk["type"]]


def estimate_task_cost(machine_type, accelerator_type, accelerator_count, duration_seconds, pricing):
    """Estimated compute, accelerator and storage cost of one pipeline step."""
    # A step that never ran (NOT_TRIGGERED) costs nothing, and we know that for sure.
    if duration_seconds is None:
        return {**zero_cost(), "price_known": True}
    hours = duration_seconds / 3600
    machine_hour = compute_cost_per_hour(machine_type, pricing)
    gpu_hour = accelerator_cost_per_hour(accelerator_type, accelerator_count, pricing)

    # A missing price counts as 0, and the estimate is marked as less sure.
    price_known = machine_hour is not None and gpu_hour is not None
    compute_cost = (machine_hour or 0) * hours
    accelerator_cost = (gpu_hour or 0) * hours
    storage_cost = storage_cost_per_hour(pricing) * hours
    return {
        "compute_cost": compute_cost,
        "accelerator_cost": accelerator_cost,
        "storage_cost": storage_cost,
        "total_cost": compute_cost + accelerator_cost + storage_cost,
        "price_known": price_known,
    }


def work_out_confidence(task_costs, run_status):
    """High = finished and all prices known; Medium = still running; Low = a price is missing."""
    if any(not task["price_known"] for task in task_costs):
        return "Low"
    if run_status not in FINISHED_STATUSES:
        return "Medium"
    return "High"


def estimate_run_cost(tasks, run_status, pricing):
    """Add up every step's estimated cost, plus the per-run pipeline fee."""
    task_costs = []
    totals = zero_cost()
    for task in tasks:
        cost = estimate_task_cost(
            task.get("machine_type"),
            task.get("accelerator_type"),
            task.get("accelerator_count", 0),
            task.get("duration_seconds"),
            pricing,
        )
        task_costs.append({
            "task_name": task.get("task_name"),
            # Copied so the screen can show why a step costs what it does.
            "machine_type": task.get("machine_type"),
            "duration_seconds": task.get("duration_seconds"),
            **cost,
        })
        for key in totals:
            totals[key] += cost[key]

    # The fee goes inside Compute because the PRD only lists Compute / Accelerator / Storage.
    compute_cost = totals["compute_cost"] + pricing["pipeline_run_fee"]
    return {
        "estimated_cost": totals["total_cost"] + pricing["pipeline_run_fee"],
        "compute_cost": compute_cost,
        "accelerator_cost": totals["accelerator_cost"],
        "storage_cost": totals["storage_cost"],
        "currency": pricing["currency"],
        "confidence": work_out_confidence(task_costs, run_status),
        "tasks": task_costs,
    }


def compare_costs(estimated_cost, actual_cost):
    """Difference and % error between estimate and actual billing (None if no actual)."""
    if actual_cost is None:
        return {"actual_cost": None, "difference": None, "percent_error": None}
    difference = estimated_cost - actual_cost
    return {
        "actual_cost": actual_cost,
        "difference": difference,
        "percent_error": difference / actual_cost * 100,
    }


# --- API route (reads settings; the functions above stay pure) ---

@router.get("/api/costs/{job_id}")
def get_run_cost(job_id: str):
    """Estimated cost of one pipeline run, split into Compute / Accelerator / Storage."""
    # A route is a plain function, so this reuses 1c's mock mode and 404 / 502 handling.
    details = pipelines.get_pipeline_details(job_id)
    estimate = estimate_run_cost(details["tasks"], details["status"], settings["pricing"])
    # No billing export yet, so there is no actual cost; 2b fills it in.
    comparison = compare_costs(estimate["estimated_cost"], None)
    return {
        "job_id": job_id,
        "status": details["status"],
        # Lets the frontend say why Actual Cost is "not available".
        "billing_export_configured": bool(settings.get("billing_table")),
        **estimate,
        **comparison,
    }
