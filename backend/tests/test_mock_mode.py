"""Mock mode must work with no Google credentials at all (demo safety net)."""

import google.auth
import pytest
from google.auth.exceptions import DefaultCredentialsError
from fastapi.testclient import TestClient

from config import settings
from main import app

client = TestClient(app)


def no_credentials(*args, **kwargs):
    raise DefaultCredentialsError("no ADC in this test")


@pytest.fixture(autouse=True)
def mock_mode_without_google(monkeypatch):
    """Mock mode on, and any accidental real Google login fails loudly."""
    monkeypatch.setitem(settings, "use_mock_data", True)
    monkeypatch.setattr(google.auth, "default", no_credentials)


def get_ok(path):
    response = client.get(path)
    assert response.status_code == 200, f"{path} -> {response.status_code} {response.text}"
    return response.json()


def test_every_read_route_works_without_credentials():
    # Each GET route the dashboard uses must answer from mock_data.json alone.
    assert get_ok("/api/health")["use_mock_data"] is True
    job_id = get_ok("/api/pipelines")[0]["job_id"]
    get_ok(f"/api/pipelines/{job_id}")
    get_ok(f"/api/costs/{job_id}")
    get_ok("/api/cost-trends")
    get_ok(f"/api/logs/{job_id}")
    get_ok("/api/models")
    get_ok("/api/deployments/options")
    endpoint_id = get_ok("/api/deployments")["deployments"][0]["endpoint_id"]
    get_ok(f"/api/endpoints/{endpoint_id}")
