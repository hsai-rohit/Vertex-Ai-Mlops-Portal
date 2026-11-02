"""Module 4 Method 2: everything about the model image - Python version, Dockerfile, build context, image name, GCS paths, and the Cloud Build call that builds and pushes it.

Used when the user gives no container image: the portal builds one with Cloud Build
from the build context made here (piece 4).
"""

import io
import tarfile
from datetime import timedelta
from pathlib import Path

from google.cloud.devtools import cloudbuild_v1

BUILD_PYTHON_VERSIONS = ["3.9", "3.10", "3.11", "3.12"]
PREDICT_ROUTE = "/predict"
HEALTH_ROUTE = "/health"
SERVING_PORT = 8080
STORAGE_LIBRARY = "google-cloud-storage==2.18.2"
BUILD_TIMEOUT_SECONDS = 1200

# The prediction server copied into every image; it runs inside the image, not in the portal.
SERVER_FILE = Path(__file__).resolve().parent.parent / "serving" / "server.py"


def build_python_version(python_version):
    """'3.11.4' -> '3.11', if we have a base image for it."""
    major_minor = ".".join(python_version.strip().split(".")[:2])
    if major_minor not in BUILD_PYTHON_VERSIONS:
        raise ValueError(
            "To build an image, Python Version must be one of 3.9, 3.10, 3.11, 3.12 "
            "(or give your own container image)"
        )
    return major_minor


def dockerfile_text(python_major_minor):
    """The Dockerfile for a custom model image."""
    lines = [
        # mirror.gcr.io is Google's copy of Docker Hub images: it avoids Docker Hub
        # pull limits on shared build machines.
        f"FROM mirror.gcr.io/library/python:{python_major_minor}-slim",
        "# LightGBM's wheel needs the OpenMP runtime (libgomp1), which the slim image leaves out.",
        "RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*",
        "WORKDIR /app",
        "COPY requirements.txt .",
        f"RUN pip install --no-cache-dir -r requirements.txt {STORAGE_LIBRARY}",
        "COPY predictor.py server.py ./",
        "# Run as a normal user, not root.",
        "RUN useradd --create-home app",
        "USER app",
        f"ENV AIP_HTTP_PORT={SERVING_PORT}",
        f"EXPOSE {SERVING_PORT}",
        'CMD ["python", "server.py"]',
    ]
    return "\n".join(lines) + "\n"


def add_text_file(tar, name, text):
    """Adds one text file to an open tar archive."""
    data = text.encode("utf-8")
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = 0o644
    tar.addfile(info, io.BytesIO(data))


def build_context(predictor_text, requirements_text, python_major_minor):
    """The .tar.gz Cloud Build needs: Dockerfile, predictor.py, requirements.txt, server.py."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        add_text_file(tar, "Dockerfile", dockerfile_text(python_major_minor))
        add_text_file(tar, "predictor.py", predictor_text)
        add_text_file(tar, "requirements.txt", requirements_text)
        add_text_file(tar, "server.py", SERVER_FILE.read_text(encoding="utf-8"))
    return buffer.getvalue()


def image_uri(region, project_id, repo, model_name, version):
    """Artifact Registry name of the image built for one model version."""
    return f"{region}-docker.pkg.dev/{project_id}/{repo}/{model_name}:{version}"


def custom_paths(bucket, model_name, version, artifact_name):
    """Where a Method 2 model's files go in GCS (same folder layout as Method 1)."""
    folder = f"registered-models/{model_name}/{version}"
    return {
        # Vertex AI passes artifact_uri to the container as AIP_STORAGE_URI.
        "artifact_uri": f"gs://{bucket}/{folder}/artifacts",
        "artifact_blob": f"{folder}/artifacts/{artifact_name}",
        # Source files are kept apart so the serving container doesn't download them.
        "source_uri": f"gs://{bucket}/{folder}/source",
        "predictor_blob": f"{folder}/source/predictor.py",
        "requirements_blob": f"{folder}/source/requirements.txt",
        "context_blob": f"{folder}/source/build-context.tar.gz",
        "metadata_blob": f"{folder}/metadata.json",
    }


def build_image(project_id, region, bucket, context_blob, image, service_account):
    """Builds and pushes the serving image with Cloud Build; returns {"id", "log_url"}."""
    source = cloudbuild_v1.StorageSource(bucket=bucket, object_=context_blob)
    build = cloudbuild_v1.Build(
        source=cloudbuild_v1.Source(storage_source=source),
        steps=[cloudbuild_v1.BuildStep(name="gcr.io/cloud-builders/docker", args=["build", "-t", image, "."])],
        # images= makes Cloud Build push the image to Artifact Registry after the step.
        images=[image],
        service_account=f"projects/{project_id}/serviceAccounts/{service_account}",
        # A user-chosen service account requires a logging option; CLOUD_LOGGING_ONLY sends the
        # build log to Cloud Logging (mlops-build-sa has logging.logWriter).
        options=cloudbuild_v1.BuildOptions(logging=cloudbuild_v1.BuildOptions.LoggingMode.CLOUD_LOGGING_ONLY),
        timeout=timedelta(seconds=BUILD_TIMEOUT_SECONDS),
    )
    client = cloudbuild_v1.CloudBuildClient()
    # The build runs in the portal's region.
    parent = f"projects/{project_id}/locations/{region}"
    operation = client.create_build(request={"parent": parent, "project_id": project_id, "build": build})
    # Read before waiting, so the error message can point to the build log.
    info = {"id": operation.metadata.build.id, "log_url": operation.metadata.build.log_url}
    try:
        operation.result(timeout=BUILD_TIMEOUT_SECONDS + 300)
    except Exception as error:
        raise RuntimeError(f"{error} (build log: {info['log_url']})") from None
    return info
