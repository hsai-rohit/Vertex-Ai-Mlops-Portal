"""Mock-mode tests for GET /api/logs/{job_id}. No Google Cloud calls. Expected values worked out by hand and agreed beforehand."""

from collections import Counter

import pytest
from fastapi.testclient import TestClient

import logs
from config import settings
from main import app

client = TestClient(app)

FAILED_RUN = "demo-training-pipeline-20261021170000"
SUCCEEDED_RUN = "demo-training-pipeline-20261020143000"
RUNNING_RUN = "demo-training-pipeline-20261022073000"


class TestLogsApi:
    """Every test here runs in mock mode (see the fixture below)."""

    @pytest.fixture(autouse=True)
    def mock_mode(self, monkeypatch):
        # monkeypatch puts the old value back after each test.
        monkeypatch.setitem(settings, "use_mock_data", True)

    def get_entries(self, job_id):
        response = client.get(f"/api/logs/{job_id}")
        assert response.status_code == 200
        return response.json()["entries"]

    def test_failed_run_oldest_first(self):
        response = client.get(f"/api/logs/{FAILED_RUN}")
        assert response.status_code == 200
        body = response.json()
        entries = body["entries"]
        assert body["job_id"] == FAILED_RUN
        assert body["max_entries"] == 500
        assert len(entries) == 15
        timestamps = [entry["timestamp"] for entry in entries]
        assert timestamps == sorted(timestamps)
        assert entries[0]["message"] == "Pipeline run: RUNNING"
        assert entries[-1]["message"] == (
            "Pipeline run: FAILED - The DAG failed because some tasks failed. The failed tasks are: [train-model]."
        )

    def test_failed_run_counts(self):
        entries = self.get_entries(FAILED_RUN)
        assert Counter(entry["severity"] for entry in entries) == {"INFO": 8, "ERROR": 5, "DEBUG": 1, "WARNING": 1}
        assert Counter(entry["task_name"] for entry in entries) == {"Run level": 5, "load-data": 5, "train-model": 5}
        assert len([entry for entry in entries if entry["payload"] is None]) == 3

    def test_sdk_error_entry(self):
        entries = self.get_entries(FAILED_RUN)
        entry = next(entry for entry in entries if entry["message"] == "Training failed")
        assert entry["severity"] == "ERROR"
        assert entry["task_name"] == "train-model"
        assert entry["payload"]["levelname"] == "INFO"
        assert entry["payload"]["stack_trace"].endswith(
            "ValueError: Deliberate failure (fail_on_purpose=True) for the dashboard demo\n"
        )
        assert entry["payload"]["pipeline"]["pipeline_run_id"] == "2222222222222222222"

    def test_logging_url(self):
        url = client.get(f"/api/logs/{FAILED_RUN}").json()["logging_url"]
        assert url.startswith("https://console.cloud.google.com/logs/query;query=")
        assert ";timeRange=2026-10-21T11:30:00Z%2F" in url
        assert "5555555555555555502" in url
        assert url.endswith(f"?project={settings['project_id']}")

    def test_succeeded_and_running_runs(self):
        entries = self.get_entries(SUCCEEDED_RUN)
        assert len(entries) == 5
        assert Counter(entry["task_name"] for entry in entries) == {
            "Run level": 2, "load-data": 1, "train-model": 1, "save-model": 1,
        }
        assert len(self.get_entries(RUNNING_RUN)) == 3

    def test_unknown_run_is_404(self):
        response = client.get("/api/logs/no-such-run")
        assert response.status_code == 404
        assert response.json()["detail"] == "Pipeline run not found: no-such-run"

    def test_cloud_logging_error_is_502(self, monkeypatch):
        def broken(job_id, log_filter):
            raise RuntimeError("boom")

        monkeypatch.setattr(logs, "load_raw_entries", broken)
        response = client.get(f"/api/logs/{FAILED_RUN}")
        assert response.status_code == 502
        detail = response.json()["detail"]
        assert detail.startswith("Could not load logs from Cloud Logging:")
        assert "boom" in detail
