"""Mock-mode tests for POST /api/models/custom (Method 2). No Google Cloud calls. Expected values worked out by hand and agreed beforehand."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import custom_models
from config import settings
from main import app

client = TestClient(app)

# The real LightGBM iris sample, so the tests check the files a user would upload.
SAMPLE = Path(__file__).resolve().parent.parent.parent / "examples" / "custom_model"
PREDICTOR = (SAMPLE / "predictor.py").read_bytes()
REQUIREMENTS = (SAMPLE / "requirements.txt").read_bytes()
MODEL = (SAMPLE / "model.txt").read_bytes()

FORM = {"model_name": "lgbm-iris", "display_name": "LightGBM iris", "description": "Custom predictor sample",
        "framework": "LightGBM", "framework_version": "4.6.0", "python_version": "3.11", "labels": "team=fraud",
        "tags": "custom", "owner": "rohit@example.com", "version": "v2", "environment": "QA"}

OWN_IMAGE = "europe-west4-docker.pkg.dev/other-project/serving/lgbm:1.0"
SKIPPED = "SKIPPED (mock mode)"


def post_custom(predictor=PREDICTOR, requirements=REQUIREMENTS, artifact=("model.txt", MODEL), container_image="", **changes):
    files = {
        "predictor_file": ("predictor.py", predictor, "text/x-python"),
        "artifact_file": (artifact[0], artifact[1], "application/octet-stream"),
    }
    # requirements=None leaves the file out of the request (CA9).
    if requirements is not None:
        files["requirements_file"] = ("requirements.txt", requirements, "text/plain")
    data = {**FORM, **changes, "container_image": container_image}
    return client.post("/api/models/custom", data=data, files=files)


class TestCustomModelsApi:
    """Every test here runs in mock mode (see the fixture below)."""

    @pytest.fixture(autouse=True)
    def mock_mode(self, monkeypatch):
        # monkeypatch puts the old values back after each test.
        monkeypatch.setitem(settings, "use_mock_data", True)
        monkeypatch.setitem(settings, "bucket", "demo-bucket")
        monkeypatch.setitem(settings, "region", "us-central1")
        monkeypatch.setitem(settings, "project_id", "demo-project")
        monkeypatch.setitem(settings, "artifact_repo", "mlops-repo")

    def test_register_with_built_image(self):  # CA1
        response = post_custom()
        assert response.status_code == 200
        body = response.json()
        metadata = body["metadata"]
        assert body["status"] == "REGISTERED"
        assert [step["name"] for step in body["steps"]] == custom_models.STEP_NAMES
        assert [step["status"] for step in body["steps"]] == ["DONE", "DONE", SKIPPED, SKIPPED, SKIPPED, SKIPPED]
        assert metadata["registration_method"] == "Method 2 (custom predictor)"
        assert metadata["serving_image"] == "us-central1-docker.pkg.dev/demo-project/mlops-repo/lgbm-iris:v2"
        assert metadata["image_source"] == "Built by Cloud Build"
        assert metadata["build"] is None
        assert metadata["artifact_location"] == "gs://demo-bucket/registered-models/lgbm-iris/v2/artifacts"
        assert metadata["source_location"] == "gs://demo-bucket/registered-models/lgbm-iris/v2/source"
        assert metadata["serving_routes"] == {"predict": "/predict", "health": "/health", "port": 8080}
        assert metadata["original_filename"] == "model.txt"
        assert metadata["file_check"] == {"file_type": "other", "size_bytes": 48463}
        assert metadata["predictor_check"] == {"size_bytes": 736, "functions": ["load", "predict"], "imports": ["lightgbm", "numpy", "os"]}
        assert metadata["requirements"] == ["lightgbm==4.6.0", "numpy==1.26.4"]
        assert metadata["labels"] == {"team": "fraud"}
        assert metadata["tags"] == ["custom"]
        assert metadata["framework"] == "LightGBM"
        assert metadata["vertex_model"] == "projects/demo-project/locations/us-central1/models/lgbm-iris"
        assert metadata["registered_at"].endswith("Z")

    def test_register_with_own_image(self):  # CA2
        response = post_custom(container_image=OWN_IMAGE)
        assert response.status_code == 200
        body = response.json()
        assert body["steps"][3]["status"] == "SKIPPED (own image)"
        assert body["metadata"]["serving_image"] == OWN_IMAGE
        assert body["metadata"]["image_source"] == "Provided by user"

    def test_existing_version_is_409(self):  # CA3
        response = post_custom(version="v1")
        assert response.status_code == 409
        assert "version v1 of lgbm-iris already exists" in response.json()["detail"]

    def test_predictor_without_predict_is_400(self):  # CA4
        response = post_custom(predictor=b"def load(d):\n    return d\n")
        assert response.status_code == 400
        assert response.json()["detail"].startswith("Validate files: predictor.py must define predict(model, instances)")

    def test_unpinned_requirement_is_400(self):  # CA5
        response = post_custom(requirements=b"lightgbm>=4.0\nnumpy==1.26.4\n")
        assert response.status_code == 400
        assert "requirements.txt line 1: write it as package==version" in response.json()["detail"]

    def test_framework_version_mismatch_is_400(self):  # CA6
        response = post_custom(framework_version="4.5.0")
        assert response.status_code == 400
        assert "pins lightgbm==4.6.0 but Framework Version is 4.5.0" in response.json()["detail"]

    def test_non_artifact_registry_image_is_400(self):  # CA7
        response = post_custom(container_image="gcr.io/p/i:1")
        assert response.status_code == 400
        assert "must be an Artifact Registry image" in response.json()["detail"]

    def test_old_python_needs_own_image(self):  # CA8
        response = post_custom(python_version="3.8")
        assert response.status_code == 400
        assert "To build an image, Python Version must be one of" in response.json()["detail"]
        assert post_custom(python_version="3.8", container_image=OWN_IMAGE).status_code == 200

    def test_missing_requirements_file_is_422(self):  # CA9
        response = post_custom(requirements=None)
        assert response.status_code == 422

    def test_oversized_predictor_is_400(self):  # CA10
        too_big = b"x = 1\n" * 200_000  # about 1.2 MB, over the 1 MB limit
        response = post_custom(predictor=too_big)
        assert response.status_code == 400
        assert "predictor.py is larger than 1 MB" in response.json()["detail"]
