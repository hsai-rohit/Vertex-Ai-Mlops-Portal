"""Module 4: Model Registration (Method 1) - routes and the Cloud Storage / Vertex AI calls.

The file check is in model_files.py, the metadata rules in model_metadata.py.
"""

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from google.api_core.exceptions import NotFound, PreconditionFailed
from google.cloud import aiplatform, storage

from config import load_mock_data, settings
import model_files
import model_metadata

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
        "registration_method": "Method 1 (model file)",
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


def version_prefix(model_name, version):
    return f"registered-models/{model_name}/{version}/"  # trailing "/" so v1 doesn't match v10


def version_folder_used(model_name, version):
    # True if any file is already stored for this version. Method 1 and Method 2 put different
    # files in the same version folder, so if_generation_match alone can't stop one method
    # from reusing a version the other registered.
    client = storage.Client(project=settings["project_id"])
    blobs = client.list_blobs(settings["bucket"], prefix=version_prefix(model_name, version), max_results=1)
    return any(True for _ in blobs)


def upload_model_file(plan, data):
    blob = model_blob(plan["paths"]["model_blob"])
    # Second line of defence after version_folder_used: if_generation_match=0 means "only if
    # no file exists yet", so two uploads at the same moment can't both win (Google checks it).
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
        # Method 2 sets these for its custom container; None for Method 1 = prebuilt container's own routes.
        serving_container_predict_route=plan.get("predict_route"),
        serving_container_health_route=plan.get("health_route"),
        serving_container_ports=plan.get("ports"),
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
        if version_folder_used(form["model_name"], form["version"]):
            raise already_exists(form)
        blob = upload_model_file(plan, data)
    except HTTPException:
        raise  # our own 409 from above, pass it on unchanged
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
        return [model_metadata.model_to_dict(model.to_dict()) for model in models]
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Could not list models from Vertex AI Model Registry: {error}")


def metadata_form(
    model_name: str = Form(...), display_name: str = Form(...), framework: str = Form(...),
    framework_version: str = Form(...), python_version: str = Form(...), owner: str = Form(...),
    version: str = Form(...), environment: str = Form(...),
    description: str = Form(""), labels: str = Form(""), tags: str = Form(""),
):
    """The 11 metadata form fields shared by Method 1 and Method 2; FastAPI fills them through Depends."""
    return {
        "model_name": model_name, "display_name": display_name, "description": description,
        "framework": framework, "framework_version": framework_version, "python_version": python_version,
        "labels": labels, "tags": tags, "owner": owner, "version": version, "environment": environment,
    }


@router.post("/api/models")
def register_model(file: UploadFile = File(...), form: dict = Depends(metadata_form)):
    """Registers one model file (Method 1). Plain def: FastAPI runs it in a thread."""
    data = model_files.read_capped(file.file, model_files.MAX_MODEL_BYTES)
    try:
        plan = prepare_registration(form, file.filename or "", data)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=f"Validate files: {error}")
    if settings["use_mock_data"]:
        return mock_registration(form, plan)
    return real_registration(form, plan, data)
