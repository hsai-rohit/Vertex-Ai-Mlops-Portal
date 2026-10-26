# Build a One-Page MLOps Portal for Google Cloud Vertex AI

## Objective

Design and implement a lightweight, production-ready MLOps web application for **Google Cloud Vertex AI** that provides a centralized interface for common operational activities performed by MLOps engineers.

The application should focus on **operational management**, **cost visibility**, **logging**, and **model lifecycle management**. It is **not** intended to replace Vertex AI Studio or the Google Cloud Console, but rather provide a simplified operational dashboard exposing only the required features.

The application should be implemented as a **single-page web application** with a backend service interacting with Google Cloud APIs.

## Functional Requirements

### Module 1: Vertex AI Pipeline Dashboard

#### Objective

Provide a consolidated view of all Vertex AI pipeline runs within a GCP project.

#### Functional Requirements

The application should display all available Vertex AI pipeline runs.

For each pipeline run, display at minimum:

- Pipeline Name
- Pipeline Run ID
- Pipeline Job ID
- Status
- Creation Time
- Start Time
- End Time
- Duration
- Pipeline Template Name
- Region
- Trigger Type (Manual / Scheduled / API)
- Labels (if available)
- Service Account Used
- Project ID

#### Additional Features

Provide:

- Search by pipeline name
- Filter by status
- Filter by creation date
- Refresh button
- Sort by latest execution

Clicking on a pipeline should display additional details including:

- Execution graph (optional)
- Individual task names
- Task status
- Machine type used by each task
- Runtime per task
- Pipeline parameters
- Links to Cloud Logging

### Module 2: Pipeline Cost Analysis

#### Objective

Provide cost visibility for every pipeline execution using two independent approaches.

#### Approach 1 – Exact Cost (Billing Export)

The application should calculate actual pipeline execution cost by querying the organization's **Cloud Billing Export dataset in BigQuery**.

##### Requirements

The system should:

- Connect to BigQuery
- Query billing export tables
- Filter billing records related to Vertex AI
- Aggregate costs by:
  - Pipeline Run
  - Pipeline ID
  - Time Window

Display:

- Total Cost
- Compute Cost
- Storage Cost
- Network Cost (if applicable)
- Accelerator Cost
- Currency
- Billing Period

##### Additional Requirements

Support:

- Cost breakdown by task
- Daily cost trend
- Monthly cost trend
- Export to CSV

#### Approach 2 – Estimated Cost

If billing export is unavailable, estimate pipeline cost.

The application should calculate estimated cost based on:

- Machine type
- Number of CPUs
- Memory
- Accelerator type
- Accelerator count
- Execution duration
- Persistent disk size
- Region pricing

The estimation engine should use configurable pricing tables.

Display:

- Estimated Cost
- Estimated Compute Cost
- Estimated Accelerator Cost
- Estimated Storage Cost
- Estimation Confidence

Also display:

- Actual Cost (if available)
- Estimated Cost
- Difference
- Percentage Error

### Module 3: Production Logging SDK

#### Objective

Develop a reusable Python MLOps SDK that can be integrated into every Vertex AI pipeline component.

The SDK should simplify standardized logging across all pipeline components while enabling end-to-end traceability in Cloud Logging.

#### SDK Requirements

The SDK should expose a simple logging API such as:

- initialize_logger(...)
- log_info(...)
- log_warning(...)
- log_error(...)
- log_exception(...)

#### Every log entry should automatically capture

##### GCP Information

- Project ID
- Region
- Service Account

##### Pipeline Information

- Pipeline Name
- Pipeline Run ID
- Pipeline Job ID
- Pipeline Template
- Experiment Name (if available)

##### Component Information

- Component Name
- Component ID
- Task ID
- Task Name
- Task Retry Count

##### Execution Information

- Timestamp
- Log Level
- Execution Duration
- Machine Type
- Hostname
- Container Image

##### Correlation Information

- Correlation ID
- Trace ID
- Request ID

##### User Metadata

Support custom metadata

Example:

- Retailer
- SKU
- Country
- Business Unit
- Model Version
- Experiment ID

#### Logging Features

The SDK should:

- Write structured JSON logs
- Push logs to Cloud Logging
- Support INFO/WARNING/ERROR/DEBUG levels
- Capture Python exceptions with stack traces
- Automatically include execution context
- Support configurable log verbosity
- Be reusable across all Vertex AI pipeline components

#### UI Integration

For every pipeline execution, users should be able to:

- View recent logs
- Filter logs by task
- Search log messages
- Filter by severity
- View structured JSON payload
- Navigate to Cloud Logging

### Module 4: Model Registration

#### Objective

Provide a simple interface for registering machine learning models into Vertex AI Model Registry.

#### Supported Registration Methods

##### Method 1

Upload serialized model artifacts

Supported formats:

- Pickle (.pkl)
- Joblib (.joblib)

##### Method 2

Provide:

- Custom prediction script
- Requirements file
- Optional custom container image

The system should package the artifacts and register the model as a **Vertex AI Custom Model**.

#### Model Metadata

During registration, capture:

- Model Name
- Display Name
- Description
- Framework
- Framework Version
- Python Version
- Artifact Location
- Labels
- Tags
- Owner
- Version
- Environment (Dev / QA / Prod)

#### Supported Framework Flavors

At minimum:

- Scikit-Learn
- XGBoost
- LightGBM
- CatBoost
- PyTorch
- TensorFlow
- Custom

#### Registration Workflow

1. Upload artifacts
2. Validate files
3. Upload artifacts to Cloud Storage
4. Register model in Vertex AI Model Registry
5. Display registration status
6. Store model metadata

### Module 5: Model Deployment

#### Objective

Deploy registered Vertex AI models directly from the application.

#### Deployment Configuration

Allow users to configure:

- Endpoint Name
- Machine Type
- Min Replica Count
- Max Replica Count
- Autoscaling
- Accelerator Type
- Accelerator Count
- Traffic Split
- Service Account
- Region
- Log endpoint request response

#### Deployment Dashboard

Display:

- Endpoint Name
- Endpoint ID
- Model Name
- Model Version
- Deployment Status
- Machine Type
- Replica Count
- Region
- Creation Time

#### Deployment Cost Tracking

For every deployed endpoint display:

- Estimated Hourly Cost
- Estimated Daily Cost
- Estimated Monthly Cost
- Accelerator Cost
- Current Machine Type
- Replica Count

Provide cost calculations based on endpoint configuration and runtime.

### Module 6: Endpoint Management

#### Objective

Allow administrators to safely manage deployed models.

#### Features

Support:

- List deployed endpoints
- View deployment details
- Undeploy a model from an endpoint
- Delete endpoint (if no models remain)
- Delete deployed model association
- Refresh deployment status

#### Safety Features

Before deletion, display:

- Endpoint Name
- Model Name
- Traffic Percentage
- Active Predictions (if available)
- Confirmation dialog

Prevent accidental deletion using confirmation prompts and appropriate validation.

## Non-Functional Requirements

### Technology Stack

- **Frontend:** React (or equivalent SPA framework)
- **Backend:** Python (FastAPI preferred)
- **Cloud Platform:** Google Cloud Platform
- **ML Platform:** Vertex AI
- **Storage:** Google Cloud Storage
- **Logging:** Cloud Logging
- **Analytics:** BigQuery
- **Authentication:** Google Cloud IAM / Application Default Credentials

### UI Requirements

The application should be a **single-page dashboard** with a clean, responsive interface organized into logical sections:

- Pipeline Dashboard
- Pipeline Cost Analysis
- Logging Viewer
- Model Registry
- Model Deployment
- Endpoint Management

Users should be able to navigate between sections without leaving the page.

## Deliverables

1. Source code (Frontend and Backend)
2. Reusable MLOps SDK for standardized logging
3. Infrastructure/configuration documentation
4. Deployment instructions
5. README with setup and usage guide
6. Sample configuration files
7. Unit tests for core backend functionality

## Expected Outcome

The completed application should demonstrate a practical, production-oriented MLOps control plane for Google Cloud Vertex AI, enabling engineers to monitor pipelines, analyze execution costs, standardize pipeline logging through a reusable SDK, manage model registration, deploy models to Vertex AI Endpoints, estimate serving costs, and safely manage deployed endpoints from a single unified interface. The solution should emphasize modularity, extensibility, and adherence to Google Cloud best practices while remaining intentionally scoped to the features outlined above.
