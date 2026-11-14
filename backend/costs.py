"""Module 2: a pipeline run's estimated cost (Approach 2) and exact cost (Approach 1).

Approach 2 lives here: the estimate functions get the pricing dict as an
argument, so the tests can use fixed agreed prices instead of config.yaml.
Approach 1's maths and BigQuery query live in billing.py. Only the functions
at the bottom read settings. No rounding here: the frontend rounds for display.
"""

from datetime import date

from fastapi import APIRouter, HTTPException

import billing
from config import load_mock_data, settings
import pipelines
# A run in one of these states will not grow any more, so its cost is final.
# Defined in run_store, which also uses it to decide which runs Refresh must ask about again.
from run_store import FINISHED_STATUSES

router = APIRouter()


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


def storage_cost_per_hour(pricing, disk_type=None, size_gb=None):
    """Hourly price of a step's boot disk, or None if its type isn't in the table."""
    # Older runs or missing data fall back to Vertex's default disk.
    if not disk_type or not size_gb:
        disk_type = pricing["default_disk"]["type"]
        size_gb = pricing["default_disk"]["size_gb"]
    gb_hour = pricing["disk_gb_hour"].get(disk_type)
    if gb_hour is None:
        return None
    return size_gb * gb_hour


def estimate_task_cost(machine_type, accelerator_type, accelerator_count, duration_seconds, pricing,
                       disk_type=None, disk_size_gb=None):
    """Estimated compute, accelerator and storage cost of one pipeline step."""
    # A step that never ran (NOT_TRIGGERED) costs nothing, and we know that for sure.
    if duration_seconds is None:
        return {**zero_cost(), "price_known": True}
    hours = duration_seconds / 3600
    machine_hour = compute_cost_per_hour(machine_type, pricing)
    gpu_hour = accelerator_cost_per_hour(accelerator_type, accelerator_count, pricing)
    disk_hour = storage_cost_per_hour(pricing, disk_type, disk_size_gb)

    # A missing price counts as 0, and the estimate is marked as less sure.
    price_known = machine_hour is not None and gpu_hour is not None and disk_hour is not None
    compute_cost = (machine_hour or 0) * hours
    accelerator_cost = (gpu_hour or 0) * hours
    storage_cost = (disk_hour or 0) * hours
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
            disk_type=task.get("boot_disk_type"),
            disk_size_gb=task.get("boot_disk_size_gb"),
        )
        task_costs.append({
            "task_name": task.get("task_name"),
            # Copied so the screen can show why a step costs what it does.
            "machine_type": task.get("machine_type"),
            "accelerator_type": task.get("accelerator_type"),
            "accelerator_count": task.get("accelerator_count", 0),
            "boot_disk_size_gb": task.get("boot_disk_size_gb"),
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
        # Lets the screen show the fee on its own "Run level" row, so the per-step Estimated column adds up to the total.
        "pipeline_run_fee": pricing["pipeline_run_fee"],
        "confidence": work_out_confidence(task_costs, run_status),
        "tasks": task_costs,
    }


def compare_costs(estimated_cost, actual_cost):
    """Difference and % error between estimate and actual billing (% error is None if there is no actual or it is 0)."""
    if actual_cost is None:
        return {"actual_cost": None, "difference": None, "percent_error": None}
    difference = estimated_cost - actual_cost
    # An actual cost of 0 (e.g. fully covered by credits) has no percentage: dividing by 0 would crash.
    percent_error = None if actual_cost == 0 else difference / actual_cost * 100
    return {
        "actual_cost": actual_cost,
        "difference": difference,
        "percent_error": percent_error,
    }


# --- Exact cost and API route (read settings; the functions above stay pure) ---

def billing_configured():
    """True if there is a billing export to read (mock mode has mock billing rows)."""
    return bool(settings["use_mock_data"] or settings.get("billing_table"))


def load_billing_rows(run_id, create_time):
    """One run's billing rows, from mock_data.json or from BigQuery."""
    if settings["use_mock_data"]:
        # No date window in mock mode, so the tests don't depend on today's date.
        return [row for row in load_mock_data("billing_rows") if row["run_id"] == run_id]
    from_date, to_date = billing.run_partition_window(create_time)
    return billing.query_billing_rows(
        settings["project_id"], settings["billing_table"], from_date, to_date, run_id
    )


def load_all_billing_rows():
    """Billing rows of every pipeline run in the last 90 days, from mock_data.json or BigQuery."""
    if settings["use_mock_data"]:
        # No date window in mock mode, so the tests don't depend on today's date.
        return load_mock_data("billing_rows")
    from_date, to_date = billing.trends_partition_window(date.today())
    # run_id is left as "", which means all runs.
    return billing.query_billing_rows(
        settings["project_id"], settings["billing_table"], from_date, to_date
    )


def actual_cost_of_run(details, estimate):
    """(actual cost summary, error message); both None if there is no actual cost yet."""
    if not billing_configured():
        return None, None
    try:
        rows = load_billing_rows(details["run_id"], details["create_time"])
    except Exception as error:
        # A BigQuery problem must not hide the estimate, so report it instead of failing.
        return None, f"Could not read the billing export: {error}"
    summary = billing.summarize_billing_rows(rows)
    if summary is None:
        # No rows yet: the billing export can lag up to a day behind a run.
        return None, None
    summary["tasks"] = billing.allocate_to_tasks(rows, estimate["tasks"])
    return summary, None


@router.get("/api/costs/{job_id}")
def get_run_cost(job_id: str):
    """Estimated and (if available) actual cost of one pipeline run."""
    # A route is a plain function, so this reuses the run-details route's mock mode and 404 / 502 handling.
    details = pipelines.get_pipeline_details(job_id)
    estimate = estimate_run_cost(details["tasks"], details["status"], settings["pricing"])
    actual, actual_error = actual_cost_of_run(details, estimate)
    # Compared in USD, the estimate's currency.
    comparison = compare_costs(estimate["estimated_cost"], actual["total_cost_usd"] if actual else None)
    return {
        "job_id": job_id,
        "run_id": details["run_id"],
        "status": details["status"],
        # Lets the frontend say why Actual Cost is "not available".
        "billing_export_configured": billing_configured(),
        **estimate,
        **comparison,
        "actual": actual,
        "actual_error": actual_error,
    }


# Its own path on purpose: /api/costs/trends would clash with /api/costs/{job_id}.
@router.get("/api/cost-trends")
def get_cost_trends():
    """Daily and monthly cost trend and cost per pipeline, for all pipeline runs."""
    if not billing_configured():
        return {"billing_export_configured": False, "currency": None, "daily": [], "monthly": [], "per_pipeline": []}
    try:
        rows = load_all_billing_rows()
    except Exception as error:
        # Unlike /api/costs/{job_id} there is no estimate here to keep, so an error status is honest.
        raise HTTPException(status_code=502, detail=f"Could not read the billing export: {error}")
    return {
        "billing_export_configured": True,
        "currency": rows[0]["currency"] if rows else None,
        "daily": billing.daily_trend(rows),
        "monthly": billing.monthly_trend(rows),
        "per_pipeline": billing.cost_per_pipeline(rows),
    }
