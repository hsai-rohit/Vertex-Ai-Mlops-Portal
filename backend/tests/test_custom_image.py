"""Tests for backend/custom_image.py. Expected values worked out by hand and agreed beforehand; nothing is built or uploaded."""

import io
import tarfile

import pytest

import custom_image


def test_build_python_version():
    assert custom_image.build_python_version("3.11.4") == "3.11"
    assert custom_image.build_python_version("3.12") == "3.12"
    for version in ("3.8", "2.7"):
        with pytest.raises(ValueError, match="must be one of 3.9, 3.10, 3.11, 3.12"):
            custom_image.build_python_version(version)


def test_dockerfile_text():
    lines = custom_image.dockerfile_text("3.11").splitlines()
    assert lines[0] == "FROM mirror.gcr.io/library/python:3.11-slim"
    assert "RUN pip install --no-cache-dir -r requirements.txt google-cloud-storage==2.18.2" in lines
    assert "USER app" in lines
    assert "ENV AIP_HTTP_PORT=8080" in lines
    assert lines[-1] == 'CMD ["python", "server.py"]'


def test_build_context():
    data = custom_image.build_context("def load(d): ...\n", "numpy==1.26.4\n", "3.11")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        assert sorted(tar.getnames()) == ["Dockerfile", "predictor.py", "requirements.txt", "server.py"]

        def text(name):
            return tar.extractfile(name).read().decode("utf-8")

        assert text("requirements.txt") == "numpy==1.26.4\n"
        assert text("server.py") == custom_image.SERVER_FILE.read_text()
        assert text("Dockerfile").startswith("FROM mirror.gcr.io/library/python:3.11-slim")


def test_image_uri():
    uri = custom_image.image_uri("asia-south1", "demo-project", "mlops-repo", "lgbm-iris", "v1")
    assert uri == "asia-south1-docker.pkg.dev/demo-project/mlops-repo/lgbm-iris:v1"


def test_custom_paths():
    assert custom_image.custom_paths("demo-bucket", "lgbm-iris", "v1", "model.txt") == {
        "artifact_uri": "gs://demo-bucket/registered-models/lgbm-iris/v1/artifacts",
        "artifact_blob": "registered-models/lgbm-iris/v1/artifacts/model.txt",
        "source_uri": "gs://demo-bucket/registered-models/lgbm-iris/v1/source",
        "predictor_blob": "registered-models/lgbm-iris/v1/source/predictor.py",
        "requirements_blob": "registered-models/lgbm-iris/v1/source/requirements.txt",
        "context_blob": "registered-models/lgbm-iris/v1/source/build-context.tar.gz",
        "metadata_blob": "registered-models/lgbm-iris/v1/metadata.json",
    }
