"""Sample training pipeline for Vertex AI (Kubeflow Pipelines v2).

What it does, in three steps:
  1. load_data   - loads the iris flower dataset and saves it as a CSV file
  2. train_model - trains a small LogisticRegression model and saves model.pkl
  3. save_model  - uploads model.pkl to the Cloud Storage bucket

Every step logs through the MLOps logging SDK (sdk/mlops_logger.py), so its
logs reach Cloud Logging as structured JSON.

Set fail_on_purpose=True to make the training step fail, so the dashboard
has a failed run to show.

How to run (from the repo root, needs config.yaml):
  .venv/bin/python pipelines/sample_pipeline.py                 # normal run
  .venv/bin/python pipelines/sample_pipeline.py --fail          # run that fails on purpose
  .venv/bin/python pipelines/sample_pipeline.py --debug         # also write DEBUG logs
  .venv/bin/python pipelines/sample_pipeline.py --fail --debug  # failing run with DEBUG logs
  .venv/bin/python pipelines/sample_pipeline.py --name churn-training-pipeline  # same steps, another name
Each command compiles the pipeline to pipelines/<name>.json and
submits it to Vertex AI (this starts a paid cloud run).
"""

import os
import re
import sys
import warnings
from datetime import datetime

# Google warns that Python 3.11 support ends in Oct 2027; harmless, hidden for a clean demo terminal
warnings.filterwarnings("ignore", category=FutureWarning, module="google.api_core")

# These imports run on the laptop, not inside the step containers
import yaml
from google.cloud import aiplatform
from kfp import compiler, dsl
from kfp.dsl import Dataset, Input, Model, Output

# Build paths from this file's folder, so the script works from any directory
PIPELINES_DIR = os.path.dirname(os.path.abspath(__file__))

# KFP copies this file into every step container and puts it on the import path,
# so steps can `import mlops_logger` without publishing a package.
SDK_FILE = os.path.normpath(os.path.join(PIPELINES_DIR, "..", "sdk", "mlops_logger.py"))

BASE_IMAGE = "python:3.11-slim"

# Used when no --name is given, so old commands still make the same runs as before.
DEFAULT_PIPELINE_NAME = "sample-training-pipeline"

# Packages for the data and training steps.
# numpy 1.26 so model.pkl also loads in an older numpy serving container.
STEP_PACKAGES = ["scikit-learn==1.5.2", "numpy==1.26.4", "pandas==2.2.3"]

# Note: each step runs in its own container, so every import must be
# written inside the step function (imports at the top of this file are not there).
# The logger values below are literals for the same reason: only the function's own
# code runs in the container (module constants aren't there). pipeline_template must
# match the @dsl.pipeline name and container_image BASE_IMAGE; pipeline_name is a
# step input, because it changes with --name.


@dsl.component(base_image=BASE_IMAGE, packages_to_install=STEP_PACKAGES,
               embedded_artifact_path=SDK_FILE)
def load_data(dataset: Output[Dataset], log_level: str, job_resource_name: str,
              run_id: str, task_name: str, task_id: str, project_id: str,
              pipeline_name: str):
    import mlops_logger
    mlops_logger.initialize_logger(
        component_name="load_data", task_name=task_name, task_id=task_id,
        job_resource_name=job_resource_name, pipeline_run_id=run_id,
        pipeline_name=pipeline_name, pipeline_template="sample-training-pipeline",
        container_image="python:3.11-slim", project_id=project_id,
        metadata={"business_unit": "mlops-demo", "model_version": "1"}, level=log_level)
    try:
        from sklearn.datasets import load_iris

        iris = load_iris(as_frame=True)
        table = iris.frame  # features plus the "target" column
        table.to_csv(dataset.path, index=False)
        mlops_logger.log_debug("Dataset columns", columns=list(table.columns))
        mlops_logger.log_info("Loaded iris dataset", rows=len(table))
    except Exception:
        # Log the error with its stack trace, then re-raise so Vertex still marks the step FAILED
        mlops_logger.log_exception("Loading data failed")
        raise


@dsl.component(base_image=BASE_IMAGE, packages_to_install=STEP_PACKAGES,
               embedded_artifact_path=SDK_FILE)
def train_model(dataset: Input[Dataset], fail_on_purpose: bool, model: Output[Model],
                log_level: str, job_resource_name: str, run_id: str, task_name: str,
                task_id: str, project_id: str,
                pipeline_name: str):
    import mlops_logger
    mlops_logger.initialize_logger(
        component_name="train_model", task_name=task_name, task_id=task_id,
        job_resource_name=job_resource_name, pipeline_run_id=run_id,
        pipeline_name=pipeline_name, pipeline_template="sample-training-pipeline",
        container_image="python:3.11-slim", project_id=project_id,
        metadata={"business_unit": "mlops-demo", "model_version": "1"}, level=log_level)
    try:
        import os
        import pickle

        import pandas as pd
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import train_test_split

        mlops_logger.log_info("Training started", fail_on_purpose=fail_on_purpose)
        if fail_on_purpose:
            mlops_logger.log_warning("fail_on_purpose is set, so this step will fail on purpose")
            raise ValueError("Deliberate failure (fail_on_purpose=True) for the dashboard demo")

        table = pd.read_csv(dataset.path)
        features = table.drop(columns=["target"])
        labels = table["target"]

        # random_state=42 so every run gets the same split and the same accuracy
        x_train, x_test, y_train, y_test = train_test_split(
            features, labels, test_size=0.2, random_state=42
        )
        mlops_logger.log_debug("Split sizes", train_rows=len(x_train), test_rows=len(x_test))
        classifier = LogisticRegression(max_iter=200)
        classifier.fit(x_train, y_train)
        mlops_logger.log_info("Training finished",
                              test_accuracy=round(classifier.score(x_test, y_test), 3))

        # Treat model.path as a folder, because Vertex AI serving expects a folder with model.pkl
        os.makedirs(model.path, exist_ok=True)
        with open(os.path.join(model.path, "model.pkl"), "wb") as file:
            pickle.dump(classifier, file)
    except Exception:
        mlops_logger.log_exception("Training failed")
        raise


@dsl.component(base_image=BASE_IMAGE, packages_to_install=["google-cloud-storage"],
               embedded_artifact_path=SDK_FILE)
def save_model(model: Input[Model], bucket: str, log_level: str, job_resource_name: str,
               run_id: str, task_name: str, task_id: str, project_id: str,
               pipeline_name: str):
    import mlops_logger
    mlops_logger.initialize_logger(
        component_name="save_model", task_name=task_name, task_id=task_id,
        job_resource_name=job_resource_name, pipeline_run_id=run_id,
        pipeline_name=pipeline_name, pipeline_template="sample-training-pipeline",
        container_image="python:3.11-slim", project_id=project_id,
        metadata={"business_unit": "mlops-demo", "model_version": "1"}, level=log_level)
    try:
        import os

        from google.cloud import storage

        blob_name = "models/sample-model/model.pkl"
        client = storage.Client()
        blob = client.bucket(bucket).blob(blob_name)
        blob.upload_from_filename(os.path.join(model.path, "model.pkl"))
        mlops_logger.log_info("Uploaded model", gcs_uri=f"gs://{bucket}/{blob_name}")
    except Exception:
        mlops_logger.log_exception("Saving model failed")
        raise


def logging_inputs(log_level, project_id, pipeline_name):
    # Vertex fills these placeholders in at run time; that's how a step learns
    # its job, run and task IDs.
    # Vertex's CLOUD_ML_PROJECT_ID holds the project number, so the pipeline passes
    # the project ID from config.yaml
    return {
        "log_level": log_level,
        "project_id": project_id,
        "pipeline_name": pipeline_name,
        "job_resource_name": dsl.PIPELINE_JOB_RESOURCE_NAME_PLACEHOLDER,
        "run_id": dsl.PIPELINE_JOB_ID_PLACEHOLDER,
        "task_name": dsl.PIPELINE_TASK_NAME_PLACEHOLDER,
        "task_id": dsl.PIPELINE_TASK_ID_PLACEHOLDER,
    }


@dsl.pipeline(
    name="sample-training-pipeline",
    description="Loads iris data, trains a LogisticRegression model, uploads model.pkl to GCS",
)
def sample_training_pipeline(bucket: str, project_id: str, fail_on_purpose: bool = False,
                             log_level: str = "INFO",
                             pipeline_name: str = DEFAULT_PIPELINE_NAME):
    # Small limits so Vertex AI picks a small, cheap machine.
    load_task = load_data(**logging_inputs(log_level, project_id, pipeline_name)).set_display_name("Load data")
    load_task.set_cpu_limit("2").set_memory_limit("4G")

    train_task = train_model(
        dataset=load_task.outputs["dataset"], fail_on_purpose=fail_on_purpose,
        **logging_inputs(log_level, project_id, pipeline_name),
    ).set_display_name("Train model")
    train_task.set_cpu_limit("2").set_memory_limit("4G")

    save_task = save_model(
        model=train_task.outputs["model"], bucket=bucket, **logging_inputs(log_level, project_id, pipeline_name),
    ).set_display_name("Save model")
    save_task.set_cpu_limit("2").set_memory_limit("4G")


def load_settings():
    config_path = os.path.join(PIPELINES_DIR, "..", "config.yaml")
    if not os.path.exists(config_path):
        raise FileNotFoundError(
            "config.yaml not found in the repo root. "
            "Copy config.example.yaml to config.yaml and fill in your values."
        )
    with open(config_path) as file:
        return yaml.safe_load(file)


def compile_pipeline(pipeline_name):
    # One file per name, so several names can be submitted at the same time
    # without overwriting each other's compiled file.
    output_path = os.path.join(PIPELINES_DIR, f"{pipeline_name}.json")
    compiler.Compiler().compile(sample_training_pipeline, output_path)
    print(f"Pipeline compiled to {output_path}")
    return output_path


def name_from_args(args):
    """The value after --name, or the default name; stops early if it is not a valid name."""
    if "--name" not in args:
        return DEFAULT_PIPELINE_NAME
    position = args.index("--name") + 1
    name = args[position] if position < len(args) else ""
    # The name also goes into the Job ID and a label, which allow only these characters.
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,49}", name):
        sys.exit(f"Bad --name {name!r}: use lowercase letters, digits and '-' (max 50).")
    return name


def submit_pipeline(settings, template_path, pipeline_name, fail_on_purpose, log_level):
    project_id = settings["project_id"]
    region = settings["region"]
    bucket = settings["bucket"]

    aiplatform.init(project=project_id, location=region)
    job = aiplatform.PipelineJob(
        display_name=pipeline_name,
        # Vertex's default Job ID uses the template name + time, so runs of different
        # names started in the same second would clash; our own ID uses the name.
        job_id=f"{pipeline_name}-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        template_path=template_path,
        # Vertex AI stores each step's outputs (dataset, model) under this folder
        pipeline_root=f"gs://{bucket}/pipeline-root",
        parameter_values={
            "bucket": bucket, "project_id": project_id, "fail_on_purpose": fail_on_purpose,
            "log_level": log_level, "pipeline_name": pipeline_name,
        },
        # Labels tag our runs so the portal can recognise them (shown in the Pipeline Dashboard)
        # The billing export groups cost by the "pipeline" label, so each name gets its own.
        # removesuffix keeps the old label "sample-training" for the default name.
        labels={"app": "mlops-portal", "pipeline": pipeline_name.removesuffix("-pipeline")},
        # No caching, so every run really executes instead of reusing cached results
        enable_caching=False,
    )
    # Run as the pipeline service account, not as the user (least privilege)
    job.submit(service_account=settings["pipeline_service_account"])

    print(f"Submitted pipeline job: {job.name}")
    print(
        f"Console: https://console.cloud.google.com/vertex-ai/pipelines/locations/"
        f"{region}/runs/{job.name}?project={project_id}"
    )


if __name__ == "__main__":
    pipeline_name = name_from_args(sys.argv)
    fail_on_purpose = "--fail" in sys.argv
    log_level = "DEBUG" if "--debug" in sys.argv else "INFO"
    template_path = compile_pipeline(pipeline_name)
    settings = load_settings()
    submit_pipeline(settings, template_path, pipeline_name, fail_on_purpose, log_level)
