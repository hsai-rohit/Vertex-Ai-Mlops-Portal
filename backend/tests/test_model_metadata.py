"""Tests for backend/model_metadata.py. Expected values worked out by hand and agreed beforehand; no Google Cloud calls."""

import re

import pytest

import model_metadata

PORTAL_LABELS = {"framework": "scikit-learn", "environment": "dev", "managed-by": "mlops-portal"}


def valid_form(**changes):
    form = {"model_name": "iris-classifier", "display_name": "Iris classifier", "description": "Sample LogisticRegression on iris",
            "framework": "Scikit-Learn", "framework_version": "1.5.2", "python_version": "3.11", "labels": "team=fraud",
            "tags": "baseline", "owner": "rohit@example.com", "version": "v1", "environment": "Dev"}
    form.update(changes)
    return form


def test_model_name():
    model_metadata.check_model_name("iris-classifier")
    for name in ["Iris", "1model", "a" * 64]:
        with pytest.raises(ValueError, match="Model Name must start"):
            model_metadata.check_model_name(name)


def test_version():
    model_metadata.check_version("v1")
    model_metadata.check_version("v2-1")
    for version in ["1.0", "v", "V1"]:
        with pytest.raises(ValueError, match="Version must look like"):
            model_metadata.check_version(version)


def test_number_version():
    model_metadata.check_number_version("1.5.2", "Framework Version")
    model_metadata.check_number_version("3.11", "Python Version")
    with pytest.raises(ValueError, match="Framework Version must look like"):
        model_metadata.check_number_version("1.5.x", "Framework Version")
    with pytest.raises(ValueError, match="Python Version must look like"):
        model_metadata.check_number_version("3", "Python Version")


def test_parse_labels():
    assert model_metadata.parse_labels("team=fraud, stage=test") == {"team": "fraud", "stage": "test"}
    assert model_metadata.parse_labels("") == {}
    assert model_metadata.parse_labels("  ") == {}
    assert model_metadata.parse_labels("owner=") == {"owner": ""}


def test_parse_labels_errors():
    with pytest.raises(ValueError, match="must be written as key=value"):
        model_metadata.parse_labels("team")
    with pytest.raises(ValueError, match="Label key 'Team'"):
        model_metadata.parse_labels("Team=x")
    with pytest.raises(ValueError, match="Label value 'Fraud Unit'"):
        model_metadata.parse_labels("team=Fraud Unit")
    with pytest.raises(ValueError, match="given twice"):
        model_metadata.parse_labels("team=a, team=b")


def test_parse_tags():
    assert model_metadata.parse_tags("baseline, iris") == ["baseline", "iris"]
    assert model_metadata.parse_tags("") == []
    assert model_metadata.parse_tags("iris, iris") == ["iris"]
    with pytest.raises(ValueError, match="Tag 'Big Model'"):
        model_metadata.parse_tags("Big Model")


def test_build_labels():
    labels = model_metadata.build_labels({"team": "fraud"}, ["baseline"], "Scikit-Learn", "Dev")
    assert labels == {"team": "fraud", "baseline": "", **PORTAL_LABELS}
    with pytest.raises(ValueError, match="set by the portal"):
        model_metadata.build_labels({"framework": "x"}, [], "Scikit-Learn", "Dev")
    with pytest.raises(ValueError, match="set by the portal"):
        model_metadata.build_labels({}, ["managed-by"], "XGBoost", "QA")
    with pytest.raises(ValueError, match="both a label and a tag"):
        model_metadata.build_labels({"team": "fraud"}, ["team"], "Scikit-Learn", "Dev")
    # 62 user labels + 3 portal labels = 65
    many = {f"k{i}": "v" for i in range(62)}
    with pytest.raises(ValueError, match="At most 64"):
        model_metadata.build_labels(many, [], "Scikit-Learn", "Dev")


def test_split_labels():
    labels = {"team": "fraud", "baseline": "", **PORTAL_LABELS, "iris": ""}
    assert model_metadata.split_labels(labels) == ({"team": "fraud", **PORTAL_LABELS}, ["baseline", "iris"])


def test_serving_image():
    prediction = "docker.pkg.dev/vertex-ai/prediction"
    assert model_metadata.serving_image("Scikit-Learn", "1.5.2", "asia-south1") == f"asia-{prediction}/sklearn-cpu.1-5:latest"
    assert model_metadata.serving_image("Scikit-Learn", "1.6.1", "asia-south1") == f"asia-{prediction}/sklearn-cpu.1-6:latest"
    assert model_metadata.serving_image("XGBoost", "2.1.3", "europe-west4") == f"europe-{prediction}/xgboost-cpu.2-1:latest"
    assert model_metadata.serving_image("XGBoost", "0.90", "us-central1") == f"us-{prediction}/xgboost-cpu.0-90:latest"
    assert model_metadata.registry_prefix("me-west1") == "us"
    message = re.escape(
        "No prebuilt Vertex AI container for Scikit-Learn 1.1 (supported: 0.20, 0.22, 0.23, 0.24, 1.0, 1.2, 1.3, 1.4, 1.5, 1.6)"
    )
    with pytest.raises(ValueError, match=message):
        model_metadata.serving_image("Scikit-Learn", "1.1.3", "asia-south1")
    with pytest.raises(ValueError, match="Method 2"):
        model_metadata.serving_image("LightGBM", "4.5.0", "asia-south1")
    with pytest.raises(ValueError, match="Method 2"):
        model_metadata.serving_image("Custom", "1.0", "asia-south1")


def test_paths_and_description():
    assert model_metadata.model_paths("my-bucket", "iris-classifier", "v1", "pickle") == {
        "artifact_uri": "gs://my-bucket/registered-models/iris-classifier/v1/artifacts",
        "model_blob": "registered-models/iris-classifier/v1/artifacts/model.pkl",
        "metadata_blob": "registered-models/iris-classifier/v1/metadata.json",
    }
    joblib_paths = model_metadata.model_paths("my-bucket", "iris-classifier", "v1", "joblib")
    assert joblib_paths["model_blob"] == "registered-models/iris-classifier/v1/artifacts/model.joblib"
    description = model_metadata.version_description("rohit@example.com", "Scikit-Learn", "1.5.2", "3.11", "Dev")
    assert description == "Owner: rohit@example.com | Framework: Scikit-Learn 1.5.2 | Python 3.11 | Environment: Dev"


def test_check_form():
    model_metadata.check_form(valid_form())
    cases = [
        (valid_form(display_name="  "), "Display Name is required"),
        (valid_form(framework="Keras"),
         "Framework must be one of: Scikit-Learn, XGBoost, LightGBM, CatBoost, PyTorch, TensorFlow, Custom"),
        (valid_form(python_version="three"), "Python Version must look like"),
        (valid_form(owner=""), "Owner is required"),
        (valid_form(environment="Staging"), "Environment must be Dev, QA or Prod"),
        (valid_form(model_name="Iris"), "Model Name must start"),
    ]
    for form, message in cases:
        with pytest.raises(ValueError, match=message):
            model_metadata.check_form(form)


def test_build_metadata():
    artifacts = "gs://my-bucket/registered-models/iris-classifier/v1/artifacts"
    registration = {"artifact_location": artifacts, "vertex_version_id": "1"}
    assert model_metadata.build_metadata(valid_form(display_name=" Iris classifier "), registration) == {
        "model_name": "iris-classifier",
        "display_name": "Iris classifier",
        "description": "Sample LogisticRegression on iris",
        "framework": "Scikit-Learn",
        "framework_version": "1.5.2",
        "python_version": "3.11",
        "owner": "rohit@example.com",
        "version": "v1",
        "environment": "Dev",
        "labels": {"team": "fraud"},
        "tags": ["baseline"],
        "artifact_location": artifacts,
        "vertex_version_id": "1",
    }
