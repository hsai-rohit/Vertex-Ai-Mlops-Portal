"""Unit tests for billing.py. Expected values were worked out by hand and agreed on 29 Oct.

Most rows use a round rate of 88 INR per USD so the sums are easy to check.
"""

from datetime import date, datetime

import pytest

import billing
from billing import (
    allocate_to_tasks,
    billing_period_label,
    cost_category,
    cost_per_pipeline,
    daily_trend,
    is_run_fee,
    monthly_trend,
    run_partition_window,
    summarize_billing_rows,
    trends_partition_window,
)

FEE = "AI Pipeline job: Managed Pipeline job count"
CORE = "Vertex AI: Training/Pipelines on E2 Instance Core running in Mumbai"
RAM = "Vertex AI: Training/Pipelines on E2 Instance Ram running in Mumbai"
DISK = "Vertex AI: Training/Pipelines on SSD backed PD Capacity in Mumbai"
GPU = "Vertex AI: Training/Pipelines on Nvidia Tesla T4 GPU running in Mumbai"
NETWORK = "Network Inter Zone Egress"


def close(value):
    """Compare money to 6 decimal places."""
    return pytest.approx(value, abs=1e-6)


def make_row(sku, cost, rate=88.0, **extra):
    """A billing row shaped like the ones the query returns; extra overrides defaults."""
    row = {
        "run_id": "run-a",
        "pipeline": "sample-training",
        "sku_description": sku,
        "currency": "INR",
        "cost": cost,
        "currency_conversion_rate": rate,
        "credits": -cost,
        "invoice_month": "202610",
        "usage_start": "2026-10-27T10:00:00Z",
        "usage_end": "2026-10-27T11:00:00Z",
    }
    row.update(extra)
    return row


def three_steps(load, train, save):
    """Estimated tasks shaped like 2a's estimate_run_cost "tasks" list (USD)."""
    return [
        {"task_name": "load-data", "total_cost": load},
        {"task_name": "train-model", "total_cost": train},
        {"task_name": "save-model", "total_cost": save},
    ]


def test_t1_sku_categories_and_run_fee():
    assert cost_category(FEE) == "compute"
    assert cost_category(CORE) == "compute"
    assert cost_category(RAM) == "compute"
    assert cost_category(DISK) == "storage"
    assert cost_category(GPU) == "accelerator"
    assert cost_category(NETWORK) == "network"
    assert is_run_fee(FEE) is True
    assert is_run_fee(CORE) is False


def test_t2_summary_of_one_run():
    rows = [
        make_row(CORE, 2.20),
        make_row(RAM, 0.88),
        make_row(DISK, 0.44, usage_end="2026-10-27T12:00:00Z"),
        make_row(CORE, 1.32),
        make_row(RAM, 0.44),
        make_row(DISK, 0.22),
        make_row(FEE, 2.64, usage_start="2026-10-27T09:00:00Z"),
    ]
    summary = summarize_billing_rows(rows)
    assert summary["compute_cost"] == close(7.48)
    assert summary["storage_cost"] == close(0.66)
    assert summary["network_cost"] == close(0)
    assert summary["accelerator_cost"] == close(0)
    assert summary["total_cost"] == close(8.14)
    assert summary["total_cost_usd"] == close(0.0925)
    assert summary["credits"] == close(-8.14)
    assert summary["currency"] == "INR"
    assert summary["billing_period"] == "October 2026"
    assert summary["usage_start"] == "2026-10-27T09:00:00Z"
    assert summary["usage_end"] == "2026-10-27T12:00:00Z"


def test_t3_no_rows_means_no_summary():
    assert summarize_billing_rows([]) is None


def test_t4_gpu_and_network_rows():
    summary = summarize_billing_rows([make_row(GPU, 41.492), make_row(NETWORK, 0.88)])
    assert summary["accelerator_cost"] == close(41.492)
    assert summary["network_cost"] == close(0.88)
    assert summary["total_cost"] == close(42.372)
    assert summary["total_cost_usd"] == close(0.4815)


def test_t5_each_row_uses_its_own_rate():
    # An average rate of 89 would give 358 / 89 = 4.0225, so this catches averaging.
    summary = summarize_billing_rows([make_row(CORE, 88.0, rate=88.0), make_row(CORE, 270.0, rate=90.0)])
    assert summary["total_cost"] == close(358.0)
    assert summary["total_cost_usd"] == close(4.00)


def test_t6_allocation_by_estimated_share():
    rows = [make_row(FEE, 2.88), make_row(CORE, 4.00), make_row(DISK, 2.00)]
    entries = allocate_to_tasks(rows, three_steps(0.02, 0.01, 0))
    assert [entry["task_name"] for entry in entries] == ["load-data", "train-model", "save-model", "Run level"]
    assert entries[0]["actual_cost"] == close(4.00)
    assert entries[0]["actual_cost_usd"] == close(0.04545455)
    assert entries[1]["actual_cost"] == close(2.00)
    assert entries[1]["actual_cost_usd"] == close(0.02272727)
    assert entries[2]["actual_cost"] == close(0)
    assert entries[2]["actual_cost_usd"] == close(0)
    assert entries[3]["actual_cost"] == close(2.88)
    assert entries[3]["actual_cost_usd"] == close(0.03272727)


def test_t7_all_estimates_zero_puts_everything_at_run_level():
    rows = [make_row(FEE, 2.88), make_row(CORE, 4.00), make_row(DISK, 2.00)]
    entries = allocate_to_tasks(rows, three_steps(0, 0, 0))
    for entry in entries[:3]:
        assert entry["actual_cost"] == close(0)
        assert entry["actual_cost_usd"] == close(0)
    assert entries[3]["task_name"] == "Run level"
    assert entries[3]["actual_cost"] == close(8.88)
    assert entries[3]["actual_cost_usd"] == close(0.10090909)


def test_t8_real_trial_rows():
    # Copied from a real trial run (the one mock SUCCEEDED uses).
    rate = 95.98874999870618
    rows = [
        make_row(FEE, 2.879663, rate),
        make_row(CORE, 0.250645, rate),
        make_row(RAM, 0.268693, rate),
        make_row(DISK, 0.131159, rate),
    ]
    summary = summarize_billing_rows(rows)
    assert summary["total_cost"] == close(3.530160)
    assert summary["compute_cost"] == close(3.399001)
    assert summary["storage_cost"] == close(0.131159)
    assert summary["total_cost_usd"] == close(0.03677681)

    # Estimates proportional to runtimes 142 s / 195 s / 75 s on the same machine.
    entries = allocate_to_tasks(rows, three_steps(0.142, 0.195, 0.075))
    assert entries[0]["actual_cost"] == close(0.224200)
    assert entries[1]["actual_cost"] == close(0.307881)
    assert entries[2]["actual_cost"] == close(0.118416)
    assert entries[3]["actual_cost"] == close(2.879663)


def test_t9_daily_and_monthly_trends():
    rows = [
        make_row(CORE, 4.40, usage_start="2026-10-27T13:00:00Z"),
        make_row(CORE, 2.64, usage_start="2026-10-27T15:30:00Z"),
        make_row(CORE, 1.76, usage_start="2026-10-28T10:00:00Z"),
        # 1 Nov in IST, but it counts in October because trends use UTC on purpose.
        make_row(CORE, 0.88, usage_start="2026-10-31T20:00:00Z"),
        make_row(CORE, 0.88, usage_start="2026-11-02T09:00:00Z"),
    ]
    daily = daily_trend(rows)
    assert [day["date"] for day in daily] == ["2026-10-27", "2026-10-28", "2026-10-31", "2026-11-02"]
    assert [day["cost"] for day in daily] == [close(7.04), close(1.76), close(0.88), close(0.88)]
    assert [day["cost_usd"] for day in daily] == [close(0.08), close(0.02), close(0.01), close(0.01)]

    monthly = monthly_trend(rows)
    assert [month["month"] for month in monthly] == ["2026-10", "2026-11"]
    assert [month["cost"] for month in monthly] == [close(9.68), close(0.88)]
    assert [month["cost_usd"] for month in monthly] == [close(0.11), close(0.01)]


def test_t10_cost_per_pipeline():
    rows = [
        make_row(CORE, 3.52, run_id="run-a", pipeline="sample-training"),
        make_row(RAM, 1.76, run_id="run-a", pipeline="sample-training"),
        make_row(CORE, 1.76, run_id="run-b", pipeline="sample-training"),
        make_row(CORE, 0.88, run_id="run-c", pipeline="other-pipeline"),
    ]
    totals = cost_per_pipeline(rows)
    assert [entry["pipeline"] for entry in totals] == ["other-pipeline", "sample-training"]
    assert [entry["runs"] for entry in totals] == [1, 2]
    assert [entry["cost"] for entry in totals] == [close(0.88), close(7.04)]
    assert [entry["cost_usd"] for entry in totals] == [close(0.01), close(0.08)]


def test_t11_partition_windows():
    assert run_partition_window("2026-10-27T08:00:30Z") == ("2026-10-26", "2026-11-01")
    assert run_partition_window("2026-10-31T22:00:00.000000Z") == ("2026-10-30", "2026-11-05")
    assert trends_partition_window(date(2026, 10, 29)) == ("2026-08-01", "2026-10-30")


def test_t12_billing_period_label():
    assert billing_period_label("202610") == "October 2026"


def test_t13_query_is_limited_to_the_portal_project(monkeypatch):
    # A fake BigQuery client records the query and its parameters; no Google call is made.
    sent = {}

    class FakeClient:
        def __init__(self, project):
            sent["client_project"] = project

        def query(self, sql, job_config):
            sent["sql"] = sql
            sent["parameters"] = {p.name: p.value for p in job_config.query_parameters}
            return self

        def result(self):
            return [{
                "run_id": "1", "pipeline": None, "sku_description": "x", "currency": "USD",
                "cost": 2, "currency_conversion_rate": 1, "credits": 0, "invoice_month": "202610",
                "usage_start": datetime(2026, 10, 27, 10), "usage_end": datetime(2026, 10, 27, 11),
            }]

    monkeypatch.setattr(billing.bigquery, "Client", FakeClient)
    rows = billing.query_billing_rows("my-project", "p.d.t", "2026-10-01", "2026-11-01", "1")
    assert "project.id = @project_id" in sent["sql"]
    assert sent["parameters"] == {
        "project_id": "my-project", "run_id": "1", "from_date": "2026-10-01", "to_date": "2026-11-01",
    }
    assert sent["client_project"] == "my-project"
    assert rows[0]["usage_start"] == "2026-10-27T10:00:00Z"
