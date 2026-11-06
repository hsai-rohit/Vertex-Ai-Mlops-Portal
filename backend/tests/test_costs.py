"""Unit tests for costs.py. Expected values were worked out by hand and agreed on 29 Oct."""

import pytest

from costs import compare_costs, estimate_run_cost, estimate_task_cost

# A copy of the pricing block in config.example.yaml, so the tests check the maths
# against the agreed numbers even if someone edits config.yaml.
TEST_PRICING = {
    "currency": "USD",
    "pipeline_run_fee": 0.03,
    "machine_types": {
        "e2-highmem-2": {"vcpus": 2, "memory_gb": 16, "vcpu_hour": 0.0301, "memory_gb_hour": 0.00404},
        "e2-standard-4": {"vcpus": 4, "memory_gb": 16, "vcpu_hour": 0.0301, "memory_gb_hour": 0.00404},
        "n1-standard-4": {"vcpus": 4, "memory_gb": 15, "vcpu_hour": 0.0436, "memory_gb_hour": 0.00585},
    },
    "accelerator_hour": {"NVIDIA_TESLA_T4": 0.4715},
    "disk_gb_hour": {"pd-ssd": 0.000321},
    "default_disk": {"type": "pd-ssd", "size_gb": 100},
}


def close(value):
    """Compare money to 6 decimal places."""
    return pytest.approx(value, abs=1e-6)


def step(name, seconds, machine="e2-highmem-2"):
    """A task dict shaped like the ones pipelines.py returns."""
    return {"task_name": name, "machine_type": machine, "duration_seconds": seconds}


# --- Per task ---

def test_t1_one_hour_e2_highmem_2():
    cost = estimate_task_cost("e2-highmem-2", None, 0, 3600, TEST_PRICING)
    assert cost["compute_cost"] == close(0.12484)
    assert cost["accelerator_cost"] == close(0)
    assert cost["storage_cost"] == close(0.0321)
    assert cost["total_cost"] == close(0.15694)
    assert cost["price_known"] is True


def test_t2_half_hour_e2_highmem_2():
    cost = estimate_task_cost("e2-highmem-2", None, 0, 1800, TEST_PRICING)
    assert cost["compute_cost"] == close(0.06242)
    assert cost["storage_cost"] == close(0.01605)
    assert cost["total_cost"] == close(0.07847)


def test_t3_n1_standard_4_with_one_t4():
    cost = estimate_task_cost("n1-standard-4", "NVIDIA_TESLA_T4", 1, 3600, TEST_PRICING)
    assert cost["compute_cost"] == close(0.26215)
    assert cost["accelerator_cost"] == close(0.4715)
    assert cost["storage_cost"] == close(0.0321)
    assert cost["total_cost"] == close(0.76575)


def test_t4_step_that_never_ran_costs_nothing():
    cost = estimate_task_cost(None, None, 0, None, TEST_PRICING)
    assert cost["compute_cost"] == 0
    assert cost["accelerator_cost"] == 0
    assert cost["storage_cost"] == 0
    assert cost["total_cost"] == 0
    assert cost["price_known"] is True


def test_t5_unknown_machine_counts_compute_as_zero():
    cost = estimate_task_cost("a2-highgpu-1g", None, 0, 3600, TEST_PRICING)
    assert cost["compute_cost"] == close(0)
    assert cost["storage_cost"] == close(0.0321)
    assert cost["total_cost"] == close(0.0321)
    assert cost["price_known"] is False


# --- Per run ---

def test_failed_run_from_1c():
    tasks = [step("a", 722), step("b", 203), step("c", None, machine=None)]
    run = estimate_run_cost(tasks, "FAILED", TEST_PRICING)
    assert run["compute_cost"] == close(0.06207694)  # includes the 0.03 fee
    assert run["accelerator_cost"] == close(0)
    assert run["storage_cost"] == close(0.00824792)
    assert run["estimated_cost"] == close(0.07032486)
    assert run["confidence"] == "High"
    assert run["currency"] == "USD"
    assert [task["task_name"] for task in run["tasks"]] == ["a", "b", "c"]


def succeeded_run_tasks():
    return [step("a", 712), step("b", 183), step("c", 41)]


def test_succeeded_run_from_1c():
    run = estimate_run_cost(succeeded_run_tasks(), "SUCCEEDED", TEST_PRICING)
    assert run["compute_cost"] == close(0.06245840)
    assert run["storage_cost"] == close(0.00834600)
    assert run["estimated_cost"] == close(0.07080440)
    assert run["confidence"] == "High"
    assert run["pipeline_run_fee"] == close(0.03)


def test_running_run_is_medium_confidence():
    run = estimate_run_cost(succeeded_run_tasks(), "RUNNING", TEST_PRICING)
    assert run["confidence"] == "Medium"


def test_unknown_machine_makes_run_low_confidence():
    tasks = succeeded_run_tasks() + [step("d", 3600, machine="a2-highgpu-1g")]
    run = estimate_run_cost(tasks, "SUCCEEDED", TEST_PRICING)
    assert run["confidence"] == "Low"


def test_c12_step_with_its_own_50_gb_disk():
    cost = estimate_task_cost("e2-highmem-2", None, 0, 3600, TEST_PRICING,
                              disk_type="pd-ssd", disk_size_gb=50)
    assert cost["compute_cost"] == close(0.12484)
    assert cost["accelerator_cost"] == close(0)
    assert cost["storage_cost"] == close(0.01605)
    assert cost["total_cost"] == close(0.14089)
    assert cost["price_known"] is True


def test_c13_gpu_step_with_no_disk_uses_default_disk():
    cost = estimate_task_cost("n1-standard-4", "NVIDIA_TESLA_T4", 1, 1800, TEST_PRICING)
    assert cost["compute_cost"] == close(0.131075)
    assert cost["accelerator_cost"] == close(0.23575)
    assert cost["storage_cost"] == close(0.01605)
    assert cost["total_cost"] == close(0.382875)
    assert cost["price_known"] is True


def test_c14_disk_type_with_no_price_counts_as_zero():
    cost = estimate_task_cost("e2-highmem-2", None, 0, 3600, TEST_PRICING,
                              disk_type="pd-balanced", disk_size_gb=100)
    assert cost["storage_cost"] == close(0)
    assert cost["total_cost"] == close(0.12484)
    assert cost["price_known"] is False


# --- Compare estimate with actual ---

def test_compare_with_actual_cost():
    result = compare_costs(0.0708, 0.0650)
    assert result["actual_cost"] == 0.0650
    assert result["difference"] == close(0.0058)
    assert result["percent_error"] == pytest.approx(8.923077, abs=1e-4)


def test_compare_without_actual_cost():
    result = compare_costs(0.0708, None)
    assert result == {"actual_cost": None, "difference": None, "percent_error": None}


def test_compare_with_zero_actual_cost_has_no_percentage():
    result = compare_costs(0.0708, 0)
    assert result["actual_cost"] == 0
    assert result["difference"] == close(0.0708)
    assert result["percent_error"] is None
