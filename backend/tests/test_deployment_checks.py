"""Tests for check_deploy_form in deployment_rules.py. Expected messages agreed on 3 Nov; no Google Cloud calls."""

import re

import pytest

from deployment_rules import check_deploy_form
# The same agreed prices as the cost tests, so the two files can't drift apart.
from test_deployment_rules import TEST_PREDICTION_PRICING

REGION = "asia-south1"


def valid_form(**changes):
    form = {"model_name": "lgbm-iris", "version_id": "1", "endpoint_name": "iris-endpoint", "region": "asia-south1",
            "machine_type": "e2-standard-2", "min_replica_count": 1, "max_replica_count": 1, "autoscaling": False,
            "target_cpu_utilization": 60, "accelerator_type": "", "accelerator_count": 0, "traffic_percentage": 100,
            "service_account": "mlops-pipeline-sa@demo-project.iam.gserviceaccount.com", "log_requests": True}
    form.update(changes)
    return form


def check(**changes):
    return check_deploy_form(valid_form(**changes), TEST_PREDICTION_PRICING, REGION)


def test_v1_valid_forms_pass():
    assert check() is None
    assert check(service_account="") is None
    assert check(autoscaling=True, max_replica_count=3, target_cpu_utilization=60) is None
    assert check(machine_type="n1-standard-4", accelerator_type="NVIDIA_TESLA_T4", accelerator_count=1) is None


def test_v2_model_and_version_needed():
    with pytest.raises(ValueError, match="Model and Version"):
        check(model_name="")


def test_v3_endpoint_name():
    with pytest.raises(ValueError, match="Endpoint Name"):
        check(endpoint_name="Iris Endpoint")


def test_v4_region_must_match():
    with pytest.raises(ValueError, match="Region: models are registered in asia-south1"):
        check(region="us-central1")


def test_v5_machine_type_needs_a_price():
    with pytest.raises(ValueError) as error:
        check(machine_type="a2-highgpu-1g")
    assert "a2-highgpu-1g has no price" in str(error.value)
    assert "e2-standard-2, e2-standard-4, n1-standard-2, n1-standard-4" in str(error.value)


def test_v6_min_replicas_at_least_one():
    with pytest.raises(ValueError, match="at least 1"):
        check(min_replica_count=0, max_replica_count=0)


def test_v7_autoscaling_off_max_equals_min():
    with pytest.raises(ValueError, match="With Autoscaling off"):
        check(min_replica_count=1, max_replica_count=2)


def test_v8_autoscaling_on_max_above_min():
    with pytest.raises(ValueError, match="With Autoscaling on"):
        check(autoscaling=True, min_replica_count=2, max_replica_count=2)


def test_v9_target_cpu_only_checked_with_autoscaling():
    for target in [0, 101]:
        with pytest.raises(ValueError, match="Target CPU"):
            check(autoscaling=True, max_replica_count=3, target_cpu_utilization=target)
    assert check(target_cpu_utilization=0) is None


def test_v10_accelerator_needs_a_price():
    with pytest.raises(ValueError, match="NVIDIA_TESLA_V100 has no price"):
        check(machine_type="n1-standard-4", accelerator_type="NVIDIA_TESLA_V100", accelerator_count=1)


def test_v11_accelerator_only_on_n1():
    with pytest.raises(ValueError, match="only be attached to N1"):
        check(accelerator_type="NVIDIA_TESLA_T4", accelerator_count=1)


def test_v12_accelerator_count():
    with pytest.raises(ValueError, match=re.escape("1, 2 or 4")):
        check(machine_type="n1-standard-4", accelerator_type="NVIDIA_TESLA_T4", accelerator_count=3)
    with pytest.raises(ValueError, match="must be 0"):
        check(accelerator_count=1)


def test_v13_traffic_split_range():
    for traffic in [101, -1]:
        with pytest.raises(ValueError, match="Traffic Split"):
            check(traffic_percentage=traffic)
    assert check(traffic_percentage=0) is None


def test_v14_service_account_email():
    with pytest.raises(ValueError, match="Service Account"):
        check(service_account="bob@gmail.com")
