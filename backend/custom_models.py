"""Module 4: Model Registration (Method 2) - custom predictor route, Cloud Storage uploads, Cloud Build and Vertex AI.

Checks are in custom_model_files.py, the image recipe in custom_image.py, shared registration code in models.py.
"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from google.api_core.exceptions import PreconditionFailed
from google.cloud.devtools import cloudbuild_v1

from config import load_mock_data, settings
import custom_image
import custom_model_files
import model_metadata
import models

router = APIRouter()

# Method 1's steps plus "Build container image" before registering.
STEP_NAMES = [
    "Upload artifacts",
    "Validate files",
    "Upload to Cloud Storage",
    "Build container image",
    "Register in Vertex AI Model Registry",
    "Store model metadata",
]
OWN_IMAGE = "SKIPPED (own image)"
BUILD_TIMEOUT_SECONDS = 1200


def choose_image(form, container_image):
    """The user's image if one is given, else the one Cloud Build will make. Raises ValueError."""
    if container_image.strip():
        image = custom_model_files.check_image_uri(container_image)
        return {"serving_image": image, "own_image": True, "build_python": None}
    # Only a built image needs a Python base image we know.
    python = custom_image.build_python_version(form["python_version"])
    image = custom_image.image_uri(
        settings["region"], settings["project_id"], settings["artifact_repo"], form["model_name"], form["version"]
    )
    return {"serving_image": image, "own_image": False, "build_python": python}


def prepare_custom_registration(form, predictor_data, requirements_data, artifact_name, artifact_data, container_image):
    """Checks the form, the three files and the image and works out everything to register. Raises ValueError."""
    model_metadata.check_form(form)
    predictor_check = custom_model_files.check_predictor(predictor_data)
    requirements = custom_model_files.parse_requirements(requirements_data)
    custom_model_files.check_framework_pin(form["framework"], form["framework_version"], requirements)
    file_check = custom_model_files.check_artifact(artifact_name, artifact_data)
    plan = choose_image(form, container_image)
    plan.update({
        "labels": model_metadata.build_labels(
            model_metadata.parse_labels(form["labels"]),
            model_metadata.parse_tags(form["tags"]),
            form["framework"],
            form["environment"],
        ),
        "paths": custom_image.custom_paths(settings["bucket"], form["model_name"], form["version"], artifact_name),
        "version_description": model_metadata.version_description(
            form["owner"].strip(), form["framework"], form["framework_version"],
            form["python_version"], form["environment"],
        ),
        # models.register_in_vertex passes these to Vertex AI for the custom container.
        "predict_route": custom_image.PREDICT_ROUTE,
        "health_route": custom_image.HEALTH_ROUTE,
        "ports": [custom_image.SERVING_PORT],
        "predictor_check": predictor_check,
        "requirements": custom_model_files.requirement_texts(requirements),
        "file_check": file_check,
        "original_filename": artifact_name,
    })
    return plan


def custom_record(form, plan, build, vertex_model, vertex_version_id):
    return model_metadata.build_metadata(form, {
        "registration_method": "Method 2 (custom predictor)",
        "artifact_location": plan["paths"]["artifact_uri"],
        "source_location": plan["paths"]["source_uri"],
        "serving_image": plan["serving_image"],
        "image_source": "Provided by user" if plan["own_image"] else "Built by Cloud Build",
        "build": build,
        "serving_routes": {"predict": plan["predict_route"], "health": plan["health_route"], "port": plan["ports"][0]},
        "original_filename": plan["original_filename"],
        "file_check": plan["file_check"],
        "predictor_check": plan["predictor_check"],
        "requirements": plan["requirements"],
        "vertex_model": vertex_model,
        "vertex_version_id": vertex_version_id,
        "registered_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    })


def step_statuses(plan, done_status):
    """The six step statuses; done_status is "DONE" (real) or MOCK_SKIPPED (mock)."""
    build = OWN_IMAGE if plan["own_image"] else done_status
    if done_status == models.MOCK_SKIPPED:
        # Mock mode only runs the checks (steps 1 and 2).
        return ["DONE", "DONE", models.MOCK_SKIPPED, build, models.MOCK_SKIPPED, models.MOCK_SKIPPED]
    return ["DONE", "DONE", "DONE", build, "DONE", "DONE"]


def steps(statuses):
    return [{"name": name, "status": status} for name, status in zip(STEP_NAMES, statuses)]


def mock_custom_registration(form, plan):
    # Mock mode checks everything but uploads, builds and registers nothing, so the mock list doesn't change.
    name = form["model_name"]
    for model in load_mock_data("models"):
        if model["model_name"] == name and form["version"] in model["version_aliases"]:
            raise models.already_exists(form)
    vertex_model = f"projects/demo-project/locations/us-central1/models/{name}"
    return {
        "status": "REGISTERED",
        "steps": steps(step_statuses(plan, models.MOCK_SKIPPED)),
        "metadata": custom_record(form, plan, None, vertex_model, "mock"),
    }


def upload_one(path, data, content_type, uploaded):
    blob = models.model_blob(path)
    # if_generation_match=0: only if no file exists yet (same rule as Method 1).
    blob.upload_from_string(data, content_type=content_type, if_generation_match=0)
    uploaded.append(blob)  # right away, so a failure halfway can still clean up


def upload_sources(plan, files, uploaded):
    """Uploads the artifact, predictor.py, requirements.txt and (if the portal builds) the build context."""
    paths = plan["paths"]
    upload_one(paths["artifact_blob"], files["artifact"], "application/octet-stream", uploaded)
    upload_one(paths["predictor_blob"], files["predictor"], "text/x-python", uploaded)
    upload_one(paths["requirements_blob"], files["requirements"], "text/plain", uploaded)
    if not plan["own_image"]:
        context = custom_image.build_context(
            files["predictor"].decode("utf-8"), files["requirements"].decode("utf-8"), plan["build_python"]
        )
        upload_one(paths["context_blob"], context, "application/gzip", uploaded)


def delete_blobs(blobs):
    # Best effort, so the same version can be tried again; the step's own error is the useful one.
    for blob in blobs:
        try:
            blob.delete()
        except Exception:
            pass


def build_image(plan):
    """Builds and pushes the serving image with Cloud Build; returns {"id", "log_url"}."""
    project = settings["project_id"]
    source = cloudbuild_v1.StorageSource(bucket=settings["bucket"], object_=plan["paths"]["context_blob"])
    build = cloudbuild_v1.Build(
        source=cloudbuild_v1.Source(storage_source=source),
        steps=[cloudbuild_v1.BuildStep(name="gcr.io/cloud-builders/docker", args=["build", "-t", plan["serving_image"], "."])],
        # images= makes Cloud Build push the image to Artifact Registry after the step.
        images=[plan["serving_image"]],
        service_account=f"projects/{project}/serviceAccounts/{settings['build_service_account']}",
        # A user-chosen service account requires a logging option; CLOUD_LOGGING_ONLY sends the
        # build log to Cloud Logging (mlops-build-sa has logging.logWriter).
        options=cloudbuild_v1.BuildOptions(logging=cloudbuild_v1.BuildOptions.LoggingMode.CLOUD_LOGGING_ONLY),
        timeout=timedelta(seconds=BUILD_TIMEOUT_SECONDS),
    )
    client = cloudbuild_v1.CloudBuildClient()
    # The build runs in the portal's region.
    parent = f"projects/{project}/locations/{settings['region']}"
    operation = client.create_build(request={"parent": parent, "project_id": project, "build": build})
    # Read before waiting, so the error message can point to the build log.
    info = {"id": operation.metadata.build.id, "log_url": operation.metadata.build.log_url}
    try:
        operation.result(timeout=BUILD_TIMEOUT_SECONDS + 300)
    except Exception as error:
        raise RuntimeError(f"{error} (build log: {info['log_url']})") from None
    return info


def upload_step(form, plan, files):
    """Step 3; returns the uploaded blobs so later steps can remove them if they fail."""
    uploaded = []
    try:
        if models.version_folder_used(form["model_name"], form["version"]):
            raise models.already_exists(form)
        upload_sources(plan, files, uploaded)
    except HTTPException:
        raise  # our own 409 from above, pass it on unchanged
    except PreconditionFailed:
        delete_blobs(uploaded)
        raise models.already_exists(form)
    except Exception as error:
        delete_blobs(uploaded)
        raise HTTPException(status_code=502, detail=f"Upload to Cloud Storage failed: {error}")
    return uploaded


def real_custom_registration(form, plan, files):
    uploaded = upload_step(form, plan, files)
    try:
        build = None if plan["own_image"] else build_image(plan)
    except Exception as error:
        delete_blobs(uploaded)
        raise HTTPException(status_code=502, detail=f"Build container image failed: {error}")
    try:
        model = models.register_in_vertex(form, plan)
    except Exception as error:
        # The pushed image stays in Artifact Registry; a retry of this version overwrites its tag.
        delete_blobs(uploaded)
        raise HTTPException(status_code=502, detail=f"Register in Vertex AI Model Registry failed: {error}")
    record = custom_record(form, plan, build, model.resource_name, model.version_id)
    try:
        models.write_metadata(plan, record)
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"Store model metadata failed (the model is registered as {model.resource_name}): {error}",
        )
    return {"status": "REGISTERED", "steps": steps(step_statuses(plan, "DONE")), "metadata": record}


@router.post("/api/models/custom")
def register_custom_model(
    predictor_file: UploadFile = File(...), requirements_file: UploadFile = File(...),
    artifact_file: UploadFile = File(...), container_image: str = Form(""),
    form: dict = Depends(models.metadata_form),
):
    """Registers a model with a custom predictor (Method 2). Plain def: FastAPI runs it in a thread (a build waits minutes)."""
    files = {
        "predictor": predictor_file.file.read(),
        "requirements": requirements_file.file.read(),
        "artifact": artifact_file.file.read(),
    }
    artifact_name = artifact_file.filename or ""
    try:
        plan = prepare_custom_registration(
            form, files["predictor"], files["requirements"], artifact_name, files["artifact"], container_image
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=f"Validate files: {error}")
    if settings["use_mock_data"]:
        return mock_custom_registration(form, plan)
    return real_custom_registration(form, plan, files)
