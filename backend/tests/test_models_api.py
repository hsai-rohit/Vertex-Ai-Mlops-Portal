"""Mock-mode tests for /api/models. No Google Cloud calls. Expected values worked out by hand and agreed beforehand."""

import pytest
from fastapi.testclient import TestClient

import models
from config import settings
from main import app

client = TestClient(app)


def fake_pickle(module, name):
    # What pickle writes for "an object of class module.name" (protocol 2, GLOBAL opcode), kept tiny
    return b"\x80\x02c" + f"{module}\n{name}\n".encode() + b")\x81}b."


SKLEARN = fake_pickle("sklearn.linear_model._logistic", "LogisticRegression")

FORM = {"model_name": "iris-classifier", "display_name": "Iris classifier", "description": "Sample LogisticRegression on iris",
        "framework": "Scikit-Learn", "framework_version": "1.5.2", "python_version": "3.11", "labels": "team=fraud",
        "tags": "baseline", "owner": "rohit@example.com", "version": "v2", "environment": "Dev"}


def post_model(data_bytes, filename="my_model.pkl", **changes):
    files = {"file": (filename, data_bytes, "application/octet-stream")}
    return client.post("/api/models", data={**FORM, **changes}, files=files)


class TestModelsApi:
    """Every test here runs in mock mode (see the fixture below)."""

    @pytest.fixture(autouse=True)
    def mock_mode(self, monkeypatch):
        # monkeypatch puts the old values back after each test.
        monkeypatch.setitem(settings, "use_mock_data", True)
        monkeypatch.setitem(settings, "bucket", "demo-bucket")
        monkeypatch.setitem(settings, "region", "us-central1")

    def test_list_models(self):
        response = client.get("/api/models")
        assert response.status_code == 200
        body = response.json()
        assert [model["model_name"] for model in body] == ["iris-classifier", "churn-xgb", "lgbm-iris"]
        assert body[0]["tags"] == ["baseline"]
        assert body[0]["labels"] == {"team": "fraud"}
        assert body[1]["version_aliases"] == ["v2"]

    def test_register_new_version(self):
        response = post_model(SKLEARN)
        assert response.status_code == 200
        body = response.json()
        metadata = body["metadata"]
        assert body["status"] == "REGISTERED"
        assert [step["name"] for step in body["steps"]] == models.STEP_NAMES
        skipped = "SKIPPED (mock mode)"
        assert [step["status"] for step in body["steps"]] == ["DONE", "DONE", skipped, skipped, skipped]
        assert metadata["artifact_location"] == "gs://demo-bucket/registered-models/iris-classifier/v2/artifacts"
        assert metadata["serving_image"] == "us-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-5:latest"
        assert metadata["file_check"] == {"file_type": "pickle", "size_bytes": 58, "modules": ["sklearn"], "scan_complete": True}
        assert metadata["original_filename"] == "my_model.pkl"
        assert metadata["registration_method"] == "Method 1 (model file)"
        assert metadata["vertex_model"] == "projects/demo-project/locations/us-central1/models/iris-classifier"
        assert metadata["labels"] == {"team": "fraud"}
        assert metadata["tags"] == ["baseline"]
        assert metadata["owner"] == "rohit@example.com"
        assert metadata["registered_at"].endswith("Z")

    def test_existing_version_is_409(self):
        response = post_model(SKLEARN, version="v1")
        assert response.status_code == 409
        assert "version v1 of iris-classifier already exists" in response.json()["detail"]

    def test_csv_file_is_400(self):
        response = post_model(b"feature,label\n1,2\n")
        assert response.status_code == 400
        assert response.json()["detail"].startswith("Validate files: This is not a pickle")

    def test_lightgbm_needs_method_2(self):
        response = post_model(SKLEARN, framework="LightGBM", framework_version="4.5.0")
        assert response.status_code == 400
        assert "Method 2" in response.json()["detail"]

    def test_bad_label_is_400(self):
        response = post_model(SKLEARN, labels="Team=x")
        assert response.status_code == 400
        assert "Label key 'Team'" in response.json()["detail"]

    def test_unsafe_file_is_400(self):
        response = post_model(fake_pickle("os", "system"), filename="evil.pkl")
        assert response.status_code == 400
        assert "unsafe code: os.system" in response.json()["detail"]

    def test_missing_file_is_422(self):
        response = client.post("/api/models", data=FORM)
        assert response.status_code == 422
