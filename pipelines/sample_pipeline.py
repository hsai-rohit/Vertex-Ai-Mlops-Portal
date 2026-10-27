"""Sample training pipeline for Vertex AI (Kubeflow Pipelines v2).

What it does, in three steps:
  1. load_data   - loads the iris flower dataset and saves it as a CSV file
  2. train_model - trains a small LogisticRegression model and saves model.pkl
  3. save_model  - uploads model.pkl to the Cloud Storage bucket

Set fail_on_purpose=True to make the training step fail, so the dashboard
has a failed run to show.

How to run (from the repo root, needs config.yaml):
  .venv/bin/python pipelines/sample_pipeline.py          # normal run
  .venv/bin/python pipelines/sample_pipeline.py --fail   # run that fails on purpose
Each command compiles the pipeline to pipelines/sample_pipeline.json and
submits it to Vertex AI (this starts a paid cloud run).
"""

import os
import sys
import warnings

# Google warns that Python 3.11 support ends in Oct 2027; harmless, hidden for a clean demo terminal
warnings.filterwarnings("ignore", category=FutureWarning, module="google.api_core")

# These imports run on the laptop, not inside the step containers
import yaml
from google.cloud import aiplatform
from kfp import compiler, dsl
from kfp.dsl import Dataset, Input, Model, Output

# Packages for the data and training steps.
# numpy 1.26 so model.pkl also loads in an older numpy serving container.
STEP_PACKAGES = ["scikit-learn==1.5.2", "numpy==1.26.4", "pandas==2.2.3"]

# Note: each step runs in its own container, so every import must be
# written inside the step function (imports at the top of this file are not there).


@dsl.component(base_image="python:3.11-slim", packages_to_install=STEP_PACKAGES)
def load_data(dataset: Output[Dataset]):
    from sklearn.datasets import load_iris

    iris = load_iris(as_frame=True)
    table = iris.frame  # features plus the "target" column
    table.to_csv(dataset.path, index=False)
    print(f"Loaded iris dataset with {len(table)} rows")


@dsl.component(base_image="python:3.11-slim", packages_to_install=STEP_PACKAGES)
def train_model(dataset: Input[Dataset], fail_on_purpose: bool, model: Output[Model]):
    import os
    import pickle

    import pandas as pd
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import train_test_split

    if fail_on_purpose:
        raise ValueError("Deliberate failure (fail_on_purpose=True) for the dashboard demo")

    table = pd.read_csv(dataset.path)
    features = table.drop(columns=["target"])
    labels = table["target"]

    # random_state=42 so every run gets the same split and the same accuracy
    x_train, x_test, y_train, y_test = train_test_split(
        features, labels, test_size=0.2, random_state=42
    )
    classifier = LogisticRegression(max_iter=200)
    classifier.fit(x_train, y_train)
    print(f"Test accuracy: {classifier.score(x_test, y_test):.3f}")

    # Treat model.path as a folder, because Vertex AI serving expects a folder with model.pkl
    os.makedirs(model.path, exist_ok=True)
    with open(os.path.join(model.path, "model.pkl"), "wb") as file:
        pickle.dump(classifier, file)


@dsl.component(base_image="python:3.11-slim", packages_to_install=["google-cloud-storage"])
def save_model(model: Input[Model], bucket: str):
    import os

    from google.cloud import storage

    blob_name = "models/sample-model/model.pkl"
    client = storage.Client()
    blob = client.bucket(bucket).blob(blob_name)
    blob.upload_from_filename(os.path.join(model.path, "model.pkl"))
    print(f"Uploaded model to gs://{bucket}/{blob_name}")


@dsl.pipeline(
    name="sample-training-pipeline",
    description="Loads iris data, trains a LogisticRegression model, uploads model.pkl to GCS",
)
def sample_training_pipeline(bucket: str, fail_on_purpose: bool = False):
    # Small limits so Vertex AI picks a small, cheap machine.
    load_task = load_data().set_display_name("Load data")
    load_task.set_cpu_limit("2").set_memory_limit("4G")

    train_task = train_model(
        dataset=load_task.outputs["dataset"], fail_on_purpose=fail_on_purpose
    ).set_display_name("Train model")
    train_task.set_cpu_limit("2").set_memory_limit("4G")

    save_task = save_model(
        model=train_task.outputs["model"], bucket=bucket
    ).set_display_name("Save model")
    save_task.set_cpu_limit("2").set_memory_limit("4G")


# Build paths from this file's folder, so the script works from any directory
PIPELINES_DIR = os.path.dirname(os.path.abspath(__file__))


def load_settings():
    config_path = os.path.join(PIPELINES_DIR, "..", "config.yaml")
    if not os.path.exists(config_path):
        raise FileNotFoundError(
            "config.yaml not found in the repo root. "
            "Copy config.example.yaml to config.yaml and fill in your values."
        )
    with open(config_path) as file:
        return yaml.safe_load(file)


def compile_pipeline():
    output_path = os.path.join(PIPELINES_DIR, "sample_pipeline.json")
    compiler.Compiler().compile(sample_training_pipeline, output_path)
    print(f"Pipeline compiled to {output_path}")
    return output_path


def submit_pipeline(settings, template_path, fail_on_purpose):
    project_id = settings["project_id"]
    region = settings["region"]
    bucket = settings["bucket"]

    aiplatform.init(project=project_id, location=region)
    job = aiplatform.PipelineJob(
        display_name="sample-training-pipeline",
        template_path=template_path,
        # Vertex AI stores each step's outputs (dataset, model) under this folder
        pipeline_root=f"gs://{bucket}/pipeline-root",
        parameter_values={"bucket": bucket, "fail_on_purpose": fail_on_purpose},
        # Labels tag our runs so the portal can recognise them (shown in the Pipeline Dashboard)
        labels={"app": "mlops-portal", "pipeline": "sample-training"},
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
    fail_on_purpose = "--fail" in sys.argv
    template_path = compile_pipeline()
    settings = load_settings()
    submit_pipeline(settings, template_path, fail_on_purpose)
