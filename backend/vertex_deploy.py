"""Module 5: Model Deployment - the Vertex AI calls (list models and endpoints, start a deployment, poll it).

Project, region and the form are passed in; errors are raised as they come, and
deployments.py turns them into the step's 400 / 502 message (like custom_image.py).
"""

from google.api_core.exceptions import NotFound
from google.cloud import aiplatform, aiplatform_v1

CPU_METRIC = "aiplatform.googleapis.com/prediction/online/cpu/utilization"


def endpoint_client(region):
    """Vertex's low-level endpoint client, for the calls the SDK only offers with waiting."""
    return aiplatform_v1.EndpointServiceClient(client_options={"api_endpoint": f"{region}-aiplatform.googleapis.com"})


def model_versions(project_id, region):
    """Registered models with all their versions, for the deploy form's pickers."""
    models = []
    for model in aiplatform.Model.list(order_by="create_time desc", project=project_id, location=region):
        registry = aiplatform.ModelRegistry(model=model.name, project=project_id, location=region)
        versions = sorted(registry.list_versions(), key=lambda version: int(version.version_id))
        models.append({
            "model_name": model.name,
            "display_name": model.display_name,
            "versions": [{"version_id": v.version_id, "version_aliases": list(v.version_aliases)} for v in versions],
        })
    return models


def endpoint_dicts(project_id, region):
    """Every endpoint in the region, as endpoint.to_dict() gives it (what deployment_rows.py reads)."""
    endpoints = aiplatform.Endpoint.list(order_by="create_time desc", project=project_id, location=region)
    return [endpoint.to_dict() for endpoint in endpoints]


def model_version_exists(project_id, region, model_name, version_id):
    try:
        aiplatform.Model(model_name=f"{model_name}@{version_id}", project=project_id, location=region)
    except NotFound:
        return False
    return True


def endpoints_called(project_id, region, endpoint_name):
    # The name passed check_deploy_form's pattern, so it can't break out of the quotes.
    return aiplatform.Endpoint.list(filter=f'display_name="{endpoint_name}"', project=project_id, location=region)


def create_endpoint(project_id, region, endpoint_name, log_requests, logs_dataset):
    # Request-response logging is an endpoint setting, chosen when the endpoint is created.
    # Vertex creates the table request_response_logging in the dataset.
    return aiplatform.Endpoint.create(
        display_name=endpoint_name,
        labels={"managed-by": "mlops-portal"},
        enable_request_response_logging=log_requests,
        request_response_logging_sampling_rate=1.0 if log_requests else None,
        request_response_logging_bq_destination_table=f"bq://{project_id}.{logs_dataset}" if log_requests else None,
        project=project_id,
        location=region,
        sync=True,
    )


def build_deployed_model(form, project_id, region):
    """The DeployedModel message that deploy_model sends: which model version, on what machines."""
    machine_spec = aiplatform_v1.MachineSpec(machine_type=form["machine_type"])
    if form["accelerator_type"]:
        machine_spec.accelerator_type = form["accelerator_type"]
        machine_spec.accelerator_count = form["accelerator_count"]
    resources = aiplatform_v1.DedicatedResources(
        machine_spec=machine_spec,
        min_replica_count=form["min_replica_count"],
        max_replica_count=form["max_replica_count"],
    )
    if form["autoscaling"]:
        resources.autoscaling_metric_specs = [
            aiplatform_v1.AutoscalingMetricSpec(metric_name=CPU_METRIC, target=form["target_cpu_utilization"])
        ]
    deployed_model = aiplatform_v1.DeployedModel(
        model=f"projects/{project_id}/locations/{region}/models/{form['model_name']}@{form['version_id']}",
        display_name=f"{form['model_name']}-v{form['version_id']}",
        dedicated_resources=resources,
    )
    # Left empty, Vertex AI uses its own default serving account.
    if form["service_account"]:
        deployed_model.service_account = form["service_account"]
    return deployed_model


def start_deploy(endpoint_resource_name, deployed_model, traffic_split, region):
    """Starts deploy_model and returns the operation ID without waiting."""
    # The SDK's deploy() waits the whole 10-20 minutes; this client returns at once and the browser polls.
    operation = endpoint_client(region).deploy_model(
        endpoint=endpoint_resource_name, deployed_model=deployed_model, traffic_split=traffic_split
    )
    return operation.operation.name.split("/")[-1]


def operation_status(project_id, region, endpoint_id, operation_id):
    """{done, error} of a deploy operation; error is Google's message if it failed."""
    name = f"projects/{project_id}/locations/{region}/endpoints/{endpoint_id}/operations/{operation_id}"
    operation = endpoint_client(region).get_operation(request={"name": name})
    error = operation.error.message if operation.HasField("error") else None
    return {"done": operation.done, "error": error}
