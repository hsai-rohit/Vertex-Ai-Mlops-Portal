"""Module 4: rules for model metadata - names, versions, labels, tags, serving container, GCS paths.

Also turns a registered Vertex model's dict into the row shown in the model list.
Pure functions, no Google Cloud calls (the routes and Google calls are in models.py, piece 3).
"""

import re

# The PRD's 7 frameworks -> the value stored in the "framework" label.
FRAMEWORK_LABELS = {
    "Scikit-Learn": "scikit-learn",
    "XGBoost": "xgboost",
    "LightGBM": "lightgbm",
    "CatBoost": "catboost",
    "PyTorch": "pytorch",
    "TensorFlow": "tensorflow",
    "Custom": "custom",
}

ENVIRONMENTS = ["Dev", "QA", "Prod"]

# Vertex AI prebuilt prediction containers, listed with
# `gcloud artifacts docker images list asia-docker.pkg.dev/vertex-ai/prediction` on 1 Nov 2026.
# Only these two load a .pkl/.joblib file; LightGBM and CatBoost have no prebuilt container,
# PyTorch needs .mar, TensorFlow a SavedModel -> Method 2 (custom predictor, part 4b).
SERVING_IMAGES = {
    "Scikit-Learn": ("sklearn-cpu", ["0.20", "0.22", "0.23", "0.24", "1.0", "1.2", "1.3", "1.4", "1.5", "1.6"]),
    "XGBoost": ("xgboost-cpu", ["0.82", "0.90", "1.1", "1.2", "1.3", "1.4", "1.5", "1.6", "1.7", "2.0", "2.1"]),
}

# Labels the portal sets itself, so users can't overwrite them.
RESERVED_LABELS = {"framework", "environment", "managed-by"}
MAX_LABELS = 64

# Vertex model ID: max 63 chars, a-z 0-9 _ -; we also require a letter first.
MODEL_NAME_PATTERN = r"^[a-z][a-z0-9_-]{0,62}$"
# Vertex version alias rule, lowercase only to keep it simple.
VERSION_PATTERN = r"^[a-z][a-z0-9-]{0,126}[a-z0-9]$"
# Framework and Python versions, e.g. 1.5.2 or 3.11.
NUMBER_VERSION_PATTERN = r"^\d+(\.\d+){1,2}$"
# Google Cloud label rules, ASCII only; values may be empty.
LABEL_KEY_PATTERN = r"^[a-z][a-z0-9_-]{0,62}$"
LABEL_VALUE_PATTERN = r"^[a-z0-9_-]{0,63}$"


def check_model_name(name):
    if not re.fullmatch(MODEL_NAME_PATTERN, name):
        raise ValueError(
            "Model Name must start with a lowercase letter and use only a-z, 0-9, - and _ (max 63 characters)"
        )


def check_version(version):
    if not re.fullmatch(VERSION_PATTERN, version):
        raise ValueError(
            "Version must look like v1 or v2-1 (lowercase letters, digits and -, starting with a letter)"
        )


def check_number_version(value, field):
    if not re.fullmatch(NUMBER_VERSION_PATTERN, value):
        raise ValueError(f"{field} must look like 1.5.2 or 3.11")


def comma_items(text):
    """Non-empty, stripped items of a comma-separated text box."""
    return [item.strip() for item in text.split(",") if item.strip()]


def parse_labels(text):
    """'team=fraud, stage=test' -> {"team": "fraud", "stage": "test"}."""
    labels = {}
    for item in comma_items(text):
        if "=" not in item:
            raise ValueError(f"Label '{item}' must be written as key=value")
        key, _, value = item.partition("=")
        key, value = key.strip(), value.strip()
        if not re.fullmatch(LABEL_KEY_PATTERN, key):
            raise ValueError(f"Label key '{key}' must start with a lowercase letter and use only a-z, 0-9, - and _")
        if not re.fullmatch(LABEL_VALUE_PATTERN, value):
            raise ValueError(f"Label value '{value}' may only use a-z, 0-9, - and _")
        if key in labels:
            raise ValueError(f"Label '{key}' is given twice")
        labels[key] = value
    return labels


def parse_tags(text):
    """'baseline, iris' -> ["baseline", "iris"], duplicates removed."""
    tags = []
    for tag in comma_items(text):
        if not re.fullmatch(LABEL_KEY_PATTERN, tag):
            raise ValueError(f"Tag '{tag}' must start with a lowercase letter and use only a-z, 0-9, - and _")
        if tag not in tags:
            tags.append(tag)
    return tags


def build_labels(user_labels, tags, framework, environment):
    """The labels dict sent to Vertex AI: user labels, tags, then the portal's own labels."""
    for key in list(user_labels) + tags:
        if key in RESERVED_LABELS:
            raise ValueError(f"Label '{key}' is set by the portal; choose another name")
    labels = dict(user_labels)
    for tag in tags:
        if tag in user_labels:
            raise ValueError(f"'{tag}' is used as both a label and a tag")
        # Vertex models have no tags field, and label values may be empty.
        labels[tag] = ""
    labels["framework"] = FRAMEWORK_LABELS[framework]
    labels["environment"] = environment.lower()
    labels["managed-by"] = "mlops-portal"
    if len(labels) > MAX_LABELS:
        raise ValueError("At most 64 labels and tags in total")
    return labels


def split_labels(labels):
    """Vertex labels -> (labels with values, sorted tags). For the model list."""
    with_values = {key: value for key, value in labels.items() if value != ""}
    tags = sorted(key for key, value in labels.items() if value == "")
    return with_values, tags


def registry_prefix(region):
    # Google copies the prebuilt images to these three registries;
    # the closest one only makes pulls faster.
    first = region.split("-")[0]
    return first if first in ("us", "europe", "asia") else "us"


def serving_image(framework, framework_version, region):
    """Prebuilt Vertex AI container URI that serves this framework version."""
    if framework not in SERVING_IMAGES:
        raise ValueError(
            f"Vertex AI has no prebuilt container that loads a {framework} .pkl/.joblib file; "
            "register it with Method 2 (custom predictor)"
        )
    image, versions = SERVING_IMAGES[framework]
    major_minor = ".".join(framework_version.split(".")[:2])
    if major_minor not in versions:
        raise ValueError(
            f"No prebuilt Vertex AI container for {framework} {major_minor} (supported: {', '.join(versions)})"
        )
    tag = major_minor.replace(".", "-")
    return f"{registry_prefix(region)}-docker.pkg.dev/vertex-ai/prediction/{image}.{tag}:latest"


def model_paths(bucket, model_name, version, file_type):
    """Where the model file and metadata.json go in the bucket."""
    # Prebuilt containers look for exactly model.pkl / model.joblib in artifact_uri,
    # so the upload is renamed; metadata.json sits outside the serving folder.
    ext = "pkl" if file_type == "pickle" else "joblib"
    folder = f"registered-models/{model_name}/{version}"
    return {
        "artifact_uri": f"gs://{bucket}/{folder}/artifacts",
        "model_blob": f"{folder}/artifacts/model.{ext}",
        "metadata_blob": f"{folder}/metadata.json",
    }


def version_description(owner, framework, framework_version, python_version, environment):
    # These fields contain @ and dots, which labels don't allow, so they are shown
    # in the Console here and stored in full in metadata.json.
    return (
        f"Owner: {owner} | Framework: {framework} {framework_version} | "
        f"Python {python_version} | Environment: {environment}"
    )


def check_form(form):
    """Checks the registration form fields (labels and tags: parse_labels / parse_tags)."""
    check_model_name(form["model_name"])
    if form["display_name"].strip() == "":
        raise ValueError("Display Name is required")
    if form["framework"] not in FRAMEWORK_LABELS:
        raise ValueError(f"Framework must be one of: {', '.join(FRAMEWORK_LABELS)}")
    check_number_version(form["framework_version"], "Framework Version")
    check_number_version(form["python_version"], "Python Version")
    if form["owner"].strip() == "":
        raise ValueError("Owner is required")
    check_version(form["version"])
    if form["environment"] not in ENVIRONMENTS:
        raise ValueError("Environment must be Dev, QA or Prod")


def build_metadata(form, registration):
    """The full record for metadata.json and the API response."""
    # The 12 PRD metadata fields plus where and when the model was registered.
    record = {
        "model_name": form["model_name"],
        "display_name": form["display_name"].strip(),
        "description": form["description"].strip(),
        "framework": form["framework"],
        "framework_version": form["framework_version"],
        "python_version": form["python_version"],
        "owner": form["owner"].strip(),
        "version": form["version"],
        "environment": form["environment"],
        "labels": parse_labels(form["labels"]),
        "tags": parse_tags(form["tags"]),
    }
    record.update(registration)
    return record


def model_to_dict(data):
    """One registered Vertex AI model (its default version, as a dict) -> a row for the model list."""
    labels, tags = split_labels(data.get("labels") or {})
    return {
        # The text after the last "/" is the model ID (same as pipelines.last_part).
        "model_name": data["name"].split("/")[-1],
        "display_name": data.get("displayName"),
        "description": data.get("description", ""),
        "version_id": data.get("versionId"),
        "version_aliases": data.get("versionAliases", []),
        "version_description": data.get("versionDescription", ""),
        "framework": labels.get("framework"),
        "environment": labels.get("environment"),
        "labels": {key: value for key, value in labels.items() if key not in RESERVED_LABELS},
        "tags": tags,
        "artifact_uri": data.get("artifactUri"),
        "serving_image": data.get("containerSpec", {}).get("imageUri"),
        "create_time": data.get("createTime"),
        "version_create_time": data.get("versionCreateTime"),
    }
