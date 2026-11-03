"""Unit tests for deployment_rules.py. Expected values worked out by hand and agreed on 3 Nov."""

import pytest

from deployment_rules import deployment_cost, traffic_split_after_deploy, traffic_split_after_undeploy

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


# --- Traffic split after undeploy (letters stand for deployed model IDs) ---

def test_u1_last_model_needs_no_split():
    assert traffic_split_after_undeploy({"a": 100}, ["a"], "a") == {}


def test_u2_other_model_takes_everything():
    result = traffic_split_after_undeploy({"a": 50, "b": 50}, ["a", "b"], "a")
    assert result == {"b": 100}
    assert sum(result.values()) == 100


def test_u3_remaining_models_keep_their_ratio():
    result = traffic_split_after_undeploy({"a": 40, "b": 10, "c": 50}, ["a", "b", "c"], "c")
    assert result == {"a": 80, "b": 20}
    assert sum(result.values()) == 100


def test_u4_leftover_percent_goes_to_first_model():
    # 53*100//75 = 70, 22*100//75 = 29; 70 + 29 = 99, so a gets the missing 1.
    result = traffic_split_after_undeploy({"a": 53, "b": 22, "c": 25}, ["a", "b", "c"], "c")
    assert result == {"a": 71, "b": 29}
    assert sum(result.values()) == 100


def test_u5_equal_models_stay_equal():
    result = traffic_split_after_undeploy({"a": 34, "b": 33, "c": 33}, ["a", "b", "c"], "a")
    assert result == {"b": 50, "c": 50}
    assert sum(result.values()) == 100


def test_u6_remaining_all_zero_share_equally():
    result = traffic_split_after_undeploy({"a": 100}, ["a", "b", "c"], "a")
    assert result == {"b": 50, "c": 50}
    assert sum(result.values()) == 100


def test_u7_equal_shares_leftover_to_first():
    result = traffic_split_after_undeploy({"a": 100}, ["a", "b", "c", "d"], "a")
    assert result == {"b": 34, "c": 33, "d": 33}
    assert sum(result.values()) == 100


def test_u8_removing_zero_percent_model_keeps_split():
    result = traffic_split_after_undeploy({"a": 100}, ["a", "b"], "b")
    assert result == {"a": 100}
    assert sum(result.values()) == 100


def test_u9_unknown_model_is_refused():
    with pytest.raises(ValueError):
        traffic_split_after_undeploy({"a": 100}, ["a"], "z")
