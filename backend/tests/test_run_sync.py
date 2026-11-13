"""Part 9b: Refresh and the paged route, with Vertex AI replaced by fakes (no GCP calls)."""

from contextlib import closing

import pytest
from fastapi.testclient import TestClient

import pipelines
import run_store
import run_sync
from config import runs_database_path, settings
import costs
from main import app
from test_costs import TEST_PRICING, close, step
from test_run_store import make_run

client = TestClient(app)


class FakeJob:
    """Stands in for a Vertex AI PipelineJob: only .name (the Job ID) is used."""

    def __init__(self, job_id):
        self.name = job_id


class FakeVertex:
    """Pretends to be Vertex AI: holds the 'cloud' runs and records what was asked."""

    def __init__(self, monkeypatch, runs):
        self.runs = {run["job_id"]: run for run in runs}
        self.fetched = []
        self.list_filters = []
        monkeypatch.setattr(run_sync.aiplatform.PipelineJob, "list", self.list_jobs)
        monkeypatch.setattr(pipelines, "fetch_pipeline_job", self.fetch)
        monkeypatch.setattr(pipelines, "job_to_dict", lambda job_id: self.runs[job_id])
        monkeypatch.setattr(pipelines, "job_details_to_dict",
                            lambda job_id: {"job_id": job_id, "status": self.runs[job_id]["status"],
                                            "tasks": []})

    def list_jobs(self, filter=None, order_by=None):
        self.list_filters.append(filter)
        newest = filter.split('"')[1] if filter else ""
        return [FakeJob(job_id) for job_id, run in self.runs.items() if run["create_time"] >= newest]

    def fetch(self, job_id):
        self.fetched.append(job_id)
        return job_id  # the faked job_to_dict / job_details_to_dict look the run up by this


@pytest.fixture(autouse=True)
def real_mode(monkeypatch):
    monkeypatch.setitem(settings, "use_mock_data", False)


def stored_runs():
    with closing(run_store.open_store(runs_database_path())) as connection:
        return {run["job_id"]: run for run in run_store.list_runs(connection, {}, limit=-1)}


def test_first_refresh_stores_every_run(monkeypatch):
    vertex = FakeVertex(monkeypatch, [make_run(1), make_run(2, "RUNNING")])
    result = client.post("/api/pipeline-runs/refresh").json()
    assert vertex.list_filters == [None]  # empty database: ask for all runs
    assert sorted(vertex.fetched) == ["job-01", "job-02"]
    assert result["new_runs"] == 2 and result["updated_runs"] == 0
    assert sorted(stored_runs()) == ["job-01", "job-02"]


def test_finished_run_is_not_fetched_again_and_unfinished_is_updated(monkeypatch):
    vertex = FakeVertex(monkeypatch, [make_run(1), make_run(2, "RUNNING")])
    client.post("/api/pipeline-runs/refresh")
    # In the 'cloud', run 2 finishes and a new run 3 starts.
    vertex.runs["job-02"] = make_run(2, "SUCCEEDED")
    vertex.runs["job-03"] = make_run(3, "PENDING")
    vertex.fetched = []

    result = client.post("/api/pipeline-runs/refresh").json()
    assert vertex.list_filters[-1] == 'create_time>="2026-11-02T10:00:00.000000Z"'
    assert sorted(vertex.fetched) == ["job-02", "job-03"]  # job-01 finished: never asked again
    assert result == {"new_runs": 1, "updated_runs": 1, "skipped_finished": 1, "vertex_calls": 1}
    assert stored_runs()["job-02"]["status"] == "SUCCEEDED"


def test_run_created_in_the_same_second_is_not_skipped(monkeypatch):
    vertex = FakeVertex(monkeypatch, [make_run(1)])
    client.post("/api/pipeline-runs/refresh")
    # A second run with exactly the same creation time as the newest stored run appears.
    twin = {**make_run(1), "job_id": "job-01-twin"}
    vertex.runs["job-01-twin"] = twin
    vertex.fetched = []

    result = client.post("/api/pipeline-runs/refresh").json()
    assert vertex.fetched == ["job-01-twin"]  # job-01 came back from the list but was skipped
    assert result["new_runs"] == 1
    assert sorted(stored_runs()) == ["job-01", "job-01-twin"]


def test_loading_pages_makes_zero_vertex_ai_calls(monkeypatch):
    with closing(run_store.open_store(runs_database_path())) as connection:
        for number in range(1, 8):
            run_store.save_run(connection, make_run(number), {"job_id": f"job-{number:02d}",
                                                              "status": "SUCCEEDED"})

    def must_not_call_vertex(*args, **kwargs):
        raise AssertionError("Vertex AI was called")

    monkeypatch.setattr(pipelines.aiplatform.PipelineJob, "list", must_not_call_vertex)
    monkeypatch.setattr(pipelines.aiplatform.PipelineJob, "get", must_not_call_vertex)
    calls_before = pipelines.VERTEX_CALLS["count"]

    page = client.get("/api/pipeline-runs?page=1&page_size=3").json()
    assert [run["job_id"] for run in page["runs"]] == ["job-04", "job-03", "job-02"]
    assert page["total"] == 7
    assert len(client.get("/api/pipelines").json()) == 7  # run pickers read the database too
    assert client.get("/api/pipelines/job-05").json()["job_id"] == "job-05"  # finished: stored details
    assert pipelines.VERTEX_CALLS["count"] == calls_before


def test_bad_page_size_is_rejected():
    assert client.get("/api/pipeline-runs?page_size=0").status_code == 422
    assert client.get("/api/pipeline-runs?page_size=101").status_code == 422


def test_vertex_error_on_refresh_is_502(monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("login expired")

    monkeypatch.setattr(run_sync.aiplatform.PipelineJob, "list", broken)
    response = client.post("/api/pipeline-runs/refresh")
    assert response.status_code == 502
    assert "login expired" in response.json()["detail"]


def test_mock_mode_uses_sample_runs_and_no_file(monkeypatch):
    monkeypatch.setitem(settings, "use_mock_data", True)
    page = client.get("/api/pipeline-runs?status=FAILED").json()
    assert page["total"] == 1 and page["runs"][0]["status"] == "FAILED"
    assert client.post("/api/pipeline-runs/refresh").json()["vertex_calls"] == 0
    assert not runs_database_path().exists()  # mock mode never writes the database file


# --- Part 9c: cost per pipeline ---

def test_refresh_saves_the_same_estimate_as_the_formula(monkeypatch):
    FakeVertex(monkeypatch, [make_run(1, "SUCCEEDED")])
    client.post("/api/pipeline-runs/refresh")
    with closing(run_store.open_store(runs_database_path())) as connection:
        row = connection.execute("SELECT estimated_cost, cost_confidence FROM runs").fetchone()
    # Compared with the unchanged 2a function, not with a number worked out by hand.
    expected = costs.estimate_run_cost([], "SUCCEEDED", settings["pricing"])
    assert row["estimated_cost"] == expected["estimated_cost"]
    assert row["cost_confidence"] == expected["confidence"]


def test_mock_cost_per_pipeline_matches_the_per_run_costs(monkeypatch):
    monkeypatch.setitem(settings, "use_mock_data", True)
    result = client.get("/api/cost-per-pipeline").json()
    [pipeline] = result["pipelines"]  # mock data has one pipeline with 3 runs
    run_ids = [run["job_id"] for run in client.get("/api/pipelines").json()]
    per_run = [client.get(f"/api/costs/{job_id}").json()["estimated_cost"] for job_id in run_ids]
    # The per-pipeline total is exactly the sum of what the per-run view shows.
    assert pipeline["runs"] == 3
    assert pipeline["total_cost"] == pytest.approx(sum(per_run))
    assert pipeline["average_cost"] == pytest.approx(sum(per_run) / 3)
    assert result["currency"] == settings["pricing"]["currency"]


def test_stored_cost_of_the_cost_proof_run_matches_the_hand_worked_value(monkeypatch):
    # The real run worked out by hand in docs/COST_PROOF.md section 4:
    # sample-training-pipeline-20261028160109, three e2-highmem-2 steps of 732, 112 and 153 s.
    # The agreed prices (TEST_PRICING = config.example.yaml's), not config.yaml, so editing config can't break it.
    monkeypatch.setitem(settings, "pricing", TEST_PRICING)
    run = make_run(1, "SUCCEEDED")
    FakeVertex(monkeypatch, [run])
    tasks = [step("load-data", 732), step("train-model", 112), step("save-model", 153)]
    monkeypatch.setattr(pipelines, "job_details_to_dict",
                        lambda job_id: {"job_id": job_id, "status": "SUCCEEDED", "tasks": tasks})
    client.post("/api/pipeline-runs/refresh")
    [pipeline] = client.get("/api/cost-per-pipeline").json()["pipelines"]
    # Expected values from COST_PROOF.md: the portal's unrounded total 0.0734636611, shown as $0.0735.
    assert pipeline["total_cost"] == close(0.0734636611)
    assert round(pipeline["total_cost"], 4) == 0.0735
    # Within $0.00002 of the by-hand total with Google's unrounded prices (0.073478): only config's rounding differs.
    assert abs(pipeline["total_cost"] - 0.073478) < 0.00002
