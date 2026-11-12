"""Part 9b: the local run database (run_store.py), with a temporary file and no GCP calls."""

import pytest

import run_store


def make_run(number, status="SUCCEEDED", name="churn-training-pipeline"):
    """A dashboard row like job_to_dict makes; run 1 is the oldest."""
    return {
        "pipeline_name": name, "run_id": f"run-{number}", "job_id": f"job-{number:02d}",
        "status": status, "create_time": f"2026-11-{number:02d}T10:00:00.000000Z",
        "start_time": f"2026-11-{number:02d}T10:00:05.000000Z", "end_time": None,
        "duration_seconds": 60, "template_name": "sample-training-pipeline",
        "region": "asia-south1", "trigger_type": "Manual", "labels": {"app": "mlops-portal"},
        "service_account": "sa@demo", "project_id": "demo-project",
    }


def store_with_runs(tmp_path, runs):
    connection = run_store.open_store(tmp_path / "test.db")
    for run in runs:
        run_store.save_run(connection, run, {"job_id": run["job_id"], "tasks": []})
    return connection


def test_save_and_read_back(tmp_path):
    run = make_run(1)
    connection = store_with_runs(tmp_path, [run])
    # The row comes back exactly as the dashboard got it before Part 9 (labels as a dict again).
    assert run_store.list_runs(connection, {}, limit=10) == [run]
    assert run_store.get_details(connection, "job-01") == {"job_id": "job-01", "tasks": []}
    assert run_store.get_details(connection, "not-stored") is None


def test_saving_a_run_again_replaces_it(tmp_path):
    connection = store_with_runs(tmp_path, [make_run(1, status="RUNNING")])
    run_store.save_run(connection, make_run(1, status="SUCCEEDED"), {})
    runs = run_store.list_runs(connection, {}, limit=10)
    assert [run["status"] for run in runs] == ["SUCCEEDED"]


def test_data_survives_closing_the_file(tmp_path):
    store_with_runs(tmp_path, [make_run(1)]).close()
    reopened = run_store.open_store(tmp_path / "test.db")
    assert run_store.count_runs(reopened, {}) == 1


def test_pagination(tmp_path):
    connection = store_with_runs(tmp_path, [make_run(number) for number in range(1, 26)])
    # Newest first: page 0 is runs 25..16, page 1 is runs 15..6, page 2 has the last 5.
    page_1 = run_store.list_runs(connection, {}, limit=10, offset=10)
    assert [run["job_id"] for run in page_1] == [f"job-{n:02d}" for n in range(15, 5, -1)]
    assert len(run_store.list_runs(connection, {}, limit=10, offset=20)) == 5
    assert run_store.count_runs(connection, {}) == 25
    oldest_first = run_store.list_runs(connection, {}, limit=2, newest_first=False)
    assert [run["job_id"] for run in oldest_first] == ["job-01", "job-02"]


def test_filters(tmp_path):
    connection = store_with_runs(tmp_path, [
        make_run(1, status="FAILED", name="churn-training-pipeline"),
        make_run(2, status="SUCCEEDED", name="fraud-detection-pipeline"),
        make_run(3, status="SUCCEEDED", name="churn-training-pipeline"),
    ])

    def job_ids(filters):
        return [run["job_id"] for run in run_store.list_runs(connection, filters, limit=10)]

    assert job_ids({"search": "CHURN"}) == ["job-03", "job-01"]  # any case, like before
    assert job_ids({"status": "SUCCEEDED"}) == ["job-03", "job-02"]
    assert job_ids({"status": "ALL"}) == ["job-03", "job-02", "job-01"]
    assert job_ids({"from_time": "2026-11-02T00:00:00.000Z", "to_time": "2026-11-02T23:59:59.999Z"}) == ["job-02"]
    assert run_store.count_runs(connection, {"search": "churn", "status": "FAILED"}) == 1


def test_unfinished_runs_and_newest_time(tmp_path):
    connection = run_store.open_store(tmp_path / "test.db")
    assert run_store.newest_create_time(connection) is None  # empty table
    for run in [make_run(1, "SUCCEEDED"), make_run(2, "RUNNING"), make_run(3, "PENDING"),
                make_run(4, "FAILED"), make_run(5, "CANCELLED")]:
        run_store.save_run(connection, run, {})
    assert sorted(run_store.get_unfinished_job_ids(connection)) == ["job-02", "job-03"]
    assert run_store.newest_create_time(connection) == "2026-11-05T10:00:00.000000Z"


def test_cost_per_pipeline(tmp_path):
    connection = run_store.open_store(tmp_path / "test.db")
    # Costs are inputs chosen for the test, so the expected sums are plain arithmetic.
    run_store.save_run(connection, make_run(1, name="churn-training-pipeline"), {}, 0.10, "High")
    run_store.save_run(connection, make_run(2, name="churn-training-pipeline"), {}, 0.20, "High")
    run_store.save_run(connection, make_run(3, name="fraud-detection-pipeline"), {}, 0.50, "High")
    run_store.save_run(connection, make_run(4, name="fraud-detection-pipeline"), {})  # no estimate
    churn, fraud = sorted(run_store.cost_per_pipeline(connection), key=lambda row: row["pipeline_name"])
    assert churn["runs"] == 2 and churn["runs_without_estimate"] == 0
    assert churn["total_cost"] == pytest.approx(0.30)
    assert churn["average_cost"] == pytest.approx(0.15)
    # A run with no estimate is counted as a run, but not in the total or the average.
    assert fraud["runs"] == 2 and fraud["runs_without_estimate"] == 1
    assert fraud["total_cost"] == pytest.approx(0.50) and fraud["average_cost"] == pytest.approx(0.50)
    # Most expensive pipeline first.
    assert [row["pipeline_name"] for row in run_store.cost_per_pipeline(connection)][0] == "fraud-detection-pipeline"
