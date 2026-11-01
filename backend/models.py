"""Module 4: Model Registration (Method 1) - routes and the Cloud Storage / Vertex AI calls.

The file check is in model_files.py, the metadata rules in model_metadata.py.
"""

import json
from datetime import datetime, timezone

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from google.api_core.exceptions import NotFound, PreconditionFailed
from google.cloud import aiplatform, storage

from config import load_mock_data, settings
import model_files
import model_metadata
import pipelines

router = APIRouter()

# PRD workflow steps 1-4 and 6; step 5 "display registration status" is this list shown in the UI.
STEP_NAMES = [
    "Upload artifacts",
    "Validate files",
    "Upload to Cloud Storage",
    "Register in Vertex AI Model Registry",
    "Store model metadata",
]
MOCK_SKIPPED = "SKIPPED (mock mode)"


def prepare_registration(form, filename, data):
    """Checks the form and file and works out everything to register. Raises ValueError."""
    model_metadata.check_form(form)
    file_check = model_files.validate_model_file(filename, data, form["framework"])
    labels = model_metadata.build_labels(
        model_metadata.parse_labels(form["labels"]),
        model_metadata.parse_tags(form["tags"]),
        form["framework"],
        form["environment"],
    )
    return {
        "file_check": file_check,
        "labels": labels,
        "serving_image": model_metadata.serving_image(form["framework"], form["framework_version"], settings["region"]),
        "paths": model_metadata.model_paths(settings["bucket"], form["model_name"], form["version"], file_check["file_type"]),
        "version_description": model_metadata.version_description(
            form["owner"].strip(), form["framework"], form["framework_version"],
            form["python_version"], form["environment"],
        ),
        "original_filename": filename,
    }


def steps(statuses):
    return [{"name": name, "status": status} for name, status in zip(STEP_NAMES, statuses)]


def already_exists(form):
    """409 for a version that is already registered (mock and real mode)."""
    return HTTPException(
        status_code=409,
        detail=f"Upload to Cloud Storage: version {form['version']} of {form['model_name']} "
        "already exists (registered versions can't be overwritten)",
    )


def registration_record(form, plan, vertex_model, vertex_version_id):
    return model_metadata.build_metadata(form, {
        "artifact_location": plan["paths"]["artifact_uri"],
        "serving_image": plan["serving_image"],
        "original_filename": plan["original_filename"],
        "file_check": plan["file_check"],
        "vertex_model": vertex_model,
        "vertex_version_id": vertex_version_id,
        "registered_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    })


def mock_registration(form, plan):
    # Mock mode checks everything but writes nothing, so the mock list doesn't change.
    name = form["model_name"]
    for model in load_mock_data("models"):
        if model["model_name"] == name and form["version"] in model["version_aliases"]:
            raise already_exists(form)
    vertex_model = f"projects/demo-project/locations/us-central1/models/{name}"
    return {
        "status": "REGISTERED",
        "steps": steps(["DONE", "DONE", MOCK_SKIPPED, MOCK_SKIPPED, MOCK_SKIPPED]),
        "metadata": registration_record(form, plan, vertex_model, "mock"),
    }


def model_blob(path):
    client = storage.Client(project=settings["project_id"])
    return client.bucket(settings["bucket"]).blob(path)


def upload_model_file(plan, data):
    blob = model_blob(plan["paths"]["model_blob"])
    # if_generation_match=0 means "only if no file exists yet", so a registered
    # version's file can never be overwritten (Google checks it, no race).
    blob.upload_from_string(data, content_type="application/octet-stream", if_generation_match=0)
    return blob


def find_parent_model(model_name):
    """The model's resource name if a model with this ID exists, else None."""
    try:
        model = aiplatform.Model(model_name=model_name, project=settings["project_id"], location=settings["region"])
    except NotFound:
        return None
    return model.resource_name


def register_in_vertex(form, plan):
    # A new Model Name becomes the model's ID; the same Model Name again becomes
    # a new Vertex version of it, and the newest version is the default.
    name = form["model_name"]
    parent = find_parent_model(name)
    return aiplatform.Model.upload(
        display_name=form["display_name"].strip(),
        description=form["description"].strip(),
        artifact_uri=plan["paths"]["artifact_uri"],
        serving_container_image_uri=plan["serving_image"],
        labels=plan["labels"],
        version_aliases=[form["version"]],
        version_description=plan["version_description"],
        is_default_version=True,
        model_id=None if parent else name,
        parent_model=parent,
        project=settings["project_id"],
        location=settings["region"],
        sync=True,
    )


def write_metadata(plan, record):
    # PRD step 6 - the full record (all 12 PRD fields + Vertex IDs), next to the artifacts folder.
    blob = model_blob(plan["paths"]["metadata_blob"])
    blob.upload_from_string(json.dumps(record, indent=2), content_type="application/json")


def real_registration(form, plan, data):
    try:
        blob = upload_model_file(plan, data)
    except PreconditionFailed:
        raise already_exists(form)
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Upload to Cloud Storage failed: {error}")
    try:
        model = register_in_vertex(form, plan)
    except Exception as error:
        try:
            # Remove the file we just uploaded, so the same version can be tried again.
            blob.delete()
        except Exception:
            pass  # keep Vertex's error, which is the useful one
        raise HTTPException(status_code=502, detail=f"Register in Vertex AI Model Registry failed: {error}")
    record = registration_record(form, plan, model.resource_name, model.version_id)
    try:
        write_metadata(plan, record)
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"Store model metadata failed (the model is registered as {model.resource_name}): {error}",
        )
    return {"status": "REGISTERED", "steps": steps(["DONE"] * 5), "metadata": record}


def model_to_dict(model):
    """Turn one Vertex AI Model (its default version) into a plain dict for the frontend."""
    data = model.to_dict()
    labels, tags = model_metadata.split_labels(data.get("labels") or {})
    return {
        "model_name": pipelines.last_part(data["name"]),
        "display_name": data.get("displayName"),
        "description": data.get("description", ""),
        "version_id": data.get("versionId"),
        "version_aliases": data.get("versionAliases", []),
        "version_description": data.get("versionDescription", ""),
        "framework": labels.get("framework"),
        "environment": labels.get("environment"),
        "labels": {key: value for key, value in labels.items() if key not in model_metadata.RESERVED_LABELS},
        "tags": tags,
        "artifact_uri": data.get("artifactUri"),
        "serving_image": data.get("containerSpec", {}).get("imageUri"),
        "create_time": data.get("createTime"),
        "version_create_time": data.get("versionCreateTime"),
    }


@router.get("/api/models")
def list_models():
    """Registered models, newest first."""
    # One row per model, showing its default (newest) version; all versions are in the Console.
    if settings["use_mock_data"]:
        return load_mock_data("models")
    try:
        models = aiplatform.Model.list(
            order_by="create_time desc", project=settings["project_id"], location=settings["region"]
        )
        return [model_to_dict(model) for model in models]
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Could not list models from Vertex AI Model Registry: {error}")


@router.post("/api/models")
def register_model(
    file: UploadFile = File(...),
    model_name: str = Form(...),
    display_name: str = Form(...),
    framework: str = Form(...),
    framework_version: str = Form(...),
    python_version: str = Form(...),
    owner: str = Form(...),
    version: str = Form(...),
    environment: str = Form(...),
    description: str = Form(""),
    labels: str = Form(""),
    tags: str = Form(""),
):
    """Registers one model file (Method 1). Plain def: FastAPI runs it in a thread."""
    form = {
        "model_name": model_name, "display_name": display_name, "description": description,
        "framework": framework, "framework_version": framework_version, "python_version": python_version,
        "labels": labels, "tags": tags, "owner": owner, "version": version, "environment": environment,
    }
    data = file.file.read()
    try:
        plan = prepare_registration(form, file.filename or "", data)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=f"Validate files: {error}")
    if settings["use_mock_data"]:
        return mock_registration(form, plan)
    return real_registration(form, plan, data)
