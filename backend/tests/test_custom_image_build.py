"""Tests for custom_image.build_image with a fake Cloud Build client. Expected values worked out by hand and agreed beforehand; no Google calls."""

from types import SimpleNamespace

import pytest

import custom_image
from google.cloud.devtools import cloudbuild_v1

Status = cloudbuild_v1.Build.Status
CONTEXT_BLOB = "registered-models/lgbm-iris/v1/source/build-context.tar.gz"
IMAGE = "asia-south1-docker.pkg.dev/demo-project/mlops-repo/lgbm-iris:v1"
SERVICE_ACCOUNT = "sa@demo-project.iam.gserviceaccount.com"


class FakeClient:
    """Stands in for CloudBuildClient: records the requests and hands out builds from a list."""

    def __init__(self, builds):
        self.builds = builds
        self.create_request = None
        self.get_requests = []

    def create_build(self, request):
        self.create_request = request
        return SimpleNamespace(metadata=SimpleNamespace(build=SimpleNamespace(id="b-1", log_url="https://log")))

    def get_build(self, request):
        self.get_requests.append(request)
        return self.builds[len(self.get_requests) - 1]


def fake_build(status, status_detail=""):
    return SimpleNamespace(status=status, status_detail=status_detail)


@pytest.fixture
def sleeps(monkeypatch):
    """time.sleep in custom_image does nothing and only counts its calls."""
    calls = []
    monkeypatch.setattr(custom_image.time, "sleep", lambda seconds: calls.append(seconds))
    return calls


def use_fake(monkeypatch, builds):
    client = FakeClient(builds)
    monkeypatch.setattr(custom_image.cloudbuild_v1, "CloudBuildClient", lambda: client)
    return client


def run_build():
    return custom_image.build_image("demo-project", "asia-south1", "demo-bucket", CONTEXT_BLOB, IMAGE, SERVICE_ACCOUNT)


def test_build_waits_until_success(monkeypatch, sleeps):  # CB1
    client = use_fake(monkeypatch, [fake_build(Status.QUEUED), fake_build(Status.WORKING), fake_build(Status.SUCCESS)])
    assert run_build() == {"id": "b-1", "log_url": "https://log"}
    assert len(client.get_requests) == 3
    assert len(sleeps) == 2
    assert client.get_requests[0]["name"] == "projects/demo-project/locations/asia-south1/builds/b-1"


def test_failed_build_raises(monkeypatch, sleeps):  # CB2
    use_fake(monkeypatch, [fake_build(Status.WORKING), fake_build(Status.FAILURE, "step 0 failed")])
    with pytest.raises(RuntimeError, match=r"Build FAILURE: step 0 failed \(build log: https://log\)"):
        run_build()


def test_create_build_request(monkeypatch, sleeps):  # CB3
    client = use_fake(monkeypatch, [fake_build(Status.SUCCESS)])
    run_build()
    request = client.create_request
    assert request["parent"] == "projects/demo-project/locations/asia-south1"
    assert request["build"].service_account == "projects/demo-project/serviceAccounts/sa@demo-project.iam.gserviceaccount.com"
    assert list(request["build"].images) == [IMAGE]
    assert request["build"].source.storage_source.object_ == CONTEXT_BLOB
