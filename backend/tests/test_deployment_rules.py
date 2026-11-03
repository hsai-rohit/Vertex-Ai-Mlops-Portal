"""Unit tests for deployment_rules.py. Expected values worked out by hand and agreed on 3 Nov."""

import pytest

from deployment_rules import deployment_cost, traffic_split_after_deploy

# A copy of the prediction_pricing block in config.example.yaml, so the tests check
# the maths against the agreed numbers even if someone edits config.yaml.
TEST_PREDICTION_PRICING = {
    "currency": "USD",
    "hours_per_month": 730,
    "machine_types": {
        "e2-standard-2": {"vcpus": 2, "memory_gb": 8, "vcpu_hour": 0.0301288, "memory_gb_hour": 0.0040376},
        "e2-standard-4": {"vcpus": 4, "memory_gb": 16, "vcpu_hour": 0.0301288, "memory_gb_hour": 0.0040376},
        "n1-standard-2": {"vcpus": 2, "memory_gb": 7.5, "vcpu_hour": 0.042, "memory_gb_hour": 0.006},
        "n1-standard-4": {"vcpus": 4, "memory_gb": 15, "vcpu_hour": 0.042, "memory_gb_hour": 0.006},
    },
    "accelerator_hour": {"NVIDIA_TESLA_T4": 0.448},
}


def close(value):
    """Compare money to 6 decimal places."""
    return pytest.approx(value, abs=1e-6)


# --- Deployment cost ---

def test_p1_e2_standard_2_one_replica_half_hour():
    cost = deployment_cost("e2-standard-2", None, 0, 1, 1800, TEST_PREDICTION_PRICING)
    assert cost["hourly_cost"] == close(0.0925584)
    assert cost["daily_cost"] == close(2.2214016)
    assert cost["monthly_cost"] == close(67.567632)
    assert cost["accelerator_cost_per_hour"] == close(0)
    assert cost["cost_so_far"] == close(0.0462792)
    assert cost["price_known"] is True


def test_p2_e2_standard_2_two_replicas():
    cost = deployment_cost("e2-standard-2", None, 0, 2, 3600, TEST_PREDICTION_PRICING)
    assert cost["hourly_cost"] == close(0.1851168)
    assert cost["daily_cost"] == close(4.4428032)
    assert cost["monthly_cost"] == close(135.135264)


def test_p3_n1_standard_4_with_one_t4():
    cost = deployment_cost("n1-standard-4", "NVIDIA_TESLA_T4", 1, 1, 3600, TEST_PREDICTION_PRICING)
    assert cost["hourly_cost"] == close(0.706)
    assert cost["daily_cost"] == close(16.944)
    assert cost["monthly_cost"] == close(515.38)
    assert cost["accelerator_cost_per_hour"] == close(0.448)
    assert cost["cost_so_far"] == close(0.706)


def test_p4_n1_standard_4_two_t4_three_replicas():
    cost = deployment_cost("n1-standard-4", "NVIDIA_TESLA_T4", 2, 3, 3600, TEST_PREDICTION_PRICING)
    assert cost["hourly_cost"] == close(3.462)
    assert cost["daily_cost"] == close(83.088)
    assert cost["monthly_cost"] == close(2527.26)
    assert cost["accelerator_cost_per_hour"] == close(2.688)


def test_p5_unknown_machine_type_has_no_price():
    cost = deployment_cost("a2-highgpu-1g", None, 0, 1, 3600, TEST_PREDICTION_PRICING)
    assert cost["price_known"] is False
    assert cost["hourly_cost"] is None
    assert cost["daily_cost"] is None
    assert cost["monthly_cost"] is None
    assert cost["accelerator_cost_per_hour"] is None
    assert cost["cost_so_far"] is None


def test_p6_no_running_time_means_no_cost_so_far():
    cost = deployment_cost("e2-standard-2", None, 0, 1, None, TEST_PREDICTION_PRICING)
    assert cost["cost_so_far"] is None
    assert cost["hourly_cost"] == close(0.0925584)


# --- Traffic split ---

def test_t1_first_model_gets_all_traffic():
    assert traffic_split_after_deploy({}, 100) == {"0": 100}


def test_t2_first_model_must_get_100_percent():
    with pytest.raises(ValueError, match="no deployed models yet"):
        traffic_split_after_deploy({}, 50)


def test_t3_half_and_half_and_input_unchanged():
    current = {"1001": 100}
    assert traffic_split_after_deploy(current, 50) == {"1001": 50, "0": 50}
    assert current == {"1001": 100}


def test_t4_two_old_models_share_the_rest():
    assert traffic_split_after_deploy({"1001": 70, "1002": 30}, 25) == {"1001": 53, "1002": 22, "0": 25}


def test_t5_new_model_takes_everything():
    assert traffic_split_after_deploy({"1001": 100}, 100) == {"0": 100}


def test_t6_new_model_gets_no_traffic():
    assert traffic_split_after_deploy({"1001": 100}, 0) == {"1001": 100, "0": 0}


def test_t7_leftover_percent_goes_to_first_model():
    assert traffic_split_after_deploy({"1001": 50, "1002": 50}, 33) == {"1001": 34, "1002": 33, "0": 33}
