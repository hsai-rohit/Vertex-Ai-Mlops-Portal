#!/bin/bash
# setup.sh - one-time Google Cloud setup for the MLOps portal.
# Creates everything the portal and the sample pipeline need.
# Safe to run again: it skips anything that already exists.
#
# Needs owner-level rights on the project (we used it on the trial project;
# in the company project the admin created these resources instead).
#
# Before running:  gcloud config configurations activate <profile>
# Run with:        bash setup.sh <project-id>

set -e   # stop at the first error, so we never continue half-configured

# ---------- 1. Settings ----------
# The project ID is passed in, so no project ID is written in this file.
PROJECT_ID="$1"
if [ -z "$PROJECT_ID" ]; then
  echo "Usage: bash setup.sh <project-id>"
  exit 1
fi
REGION="asia-south1"
BUCKET="${PROJECT_ID}-mlops"            # project ID makes the name globally unique
REPO="mlops-repo"                       # Artifact Registry (Docker images)
SA_NAME="mlops-pipeline-sa"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
BUILD_SA_NAME="mlops-build-sa"
BUILD_SA_EMAIL="${BUILD_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

# Show what will happen and ask first, so we never set up the wrong project.
echo "Project: $PROJECT_ID   Region: $REGION   Account: $(gcloud config get-value account 2>/dev/null)"
read -p "Set up this project? (y/n) " ANSWER
if [ "$ANSWER" != "y" ]; then
  echo "Stopped. Nothing was changed."
  exit 0
fi

# ---------- 2. Turn on the Google Cloud APIs we use ----------
# The 7 APIs from the access request, plus the IAM API (needed to create
# the service account ourselves on the trial project).
echo "Enabling APIs (can take a minute)..."
gcloud services enable --project="$PROJECT_ID" \
  aiplatform.googleapis.com \
  storage.googleapis.com \
  bigquery.googleapis.com \
  logging.googleapis.com \
  artifactregistry.googleapis.com \
  compute.googleapis.com \
  cloudbuild.googleapis.com \
  iam.googleapis.com > /dev/null 2>&1 \
  || echo "  Could not enable APIs (needs Service Usage Admin). Ask the project owner to check they are on."

# ---------- 3. Cloud Storage bucket (pipeline files + model artifacts) ----------
if gcloud storage buckets describe "gs://$BUCKET" > /dev/null 2>&1; then
  echo "Bucket gs://$BUCKET already exists, skipping"
else
  gcloud storage buckets create "gs://$BUCKET" --project="$PROJECT_ID" \
    --location="$REGION" \
    --default-storage-class=STANDARD \
    --uniform-bucket-level-access
fi

# ---------- 4. Artifact Registry repo (custom prediction images, Module 4) ----------
if gcloud artifacts repositories describe "$REPO" --location="$REGION" --project="$PROJECT_ID" > /dev/null 2>&1; then
  echo "Repository $REPO already exists, skipping"
else
  gcloud artifacts repositories create "$REPO" --project="$PROJECT_ID" \
    --repository-format=docker \
    --location="$REGION" \
    --description="Docker images for the MLOps portal"
fi

# ---------- 5. Service account that pipelines and endpoints run as ----------
if gcloud iam service-accounts describe "$SA_EMAIL" --project="$PROJECT_ID" > /dev/null 2>&1; then
  echo "Service account $SA_NAME already exists, skipping"
else
  gcloud iam service-accounts create "$SA_NAME" --project="$PROJECT_ID" \
    --display-name="MLOps pipeline service account"
  echo "Waiting 15 seconds for the new service account to be visible..."
  sleep 15
fi

# Least privilege: only the roles a pipeline step actually needs.
# Granting project-wide roles needs Project IAM Admin. In the company project
# only the owner has that, so if it fails we print a message and carry on.
#   aiplatform.user         -> run Vertex AI jobs
#   logging.logWriter       -> write logs (our logging SDK)
#   artifactregistry.reader -> pull our Docker images
#   storage.objectAdmin     -> read/write files, but only in OUR bucket (below)
for ROLE in roles/aiplatform.user roles/logging.logWriter \
            roles/artifactregistry.reader; do
  echo "Granting $ROLE to $SA_NAME"
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:$SA_EMAIL" \
    --role="$ROLE" \
    --condition=None > /dev/null 2>&1 \
    || echo "  Not allowed to grant $ROLE (needs Project IAM Admin). Ask the project owner."
done

echo "Granting roles/storage.objectAdmin on gs://$BUCKET only"
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member="serviceAccount:$SA_EMAIL" \
  --role="roles/storage.objectAdmin" > /dev/null

# ---------- 6. Service account that Cloud Build runs as (Method 2 images, Module 4) ----------
if gcloud iam service-accounts describe "$BUILD_SA_EMAIL" --project="$PROJECT_ID" > /dev/null 2>&1; then
  echo "Service account $BUILD_SA_NAME already exists, skipping"
else
  gcloud iam service-accounts create "$BUILD_SA_NAME" --project="$PROJECT_ID" \
    --display-name="MLOps portal image builds"
  echo "Waiting 15 seconds for the new service account to be visible..."
  sleep 15
fi

# Its own account, because a build runs pip install on the user's requirements,
# which can run package code. So this account gets only three rights:
#   storage.objectViewer     -> read the build context, only in OUR bucket
#   artifactregistry.writer  -> push the image, only to OUR repo
#   logging.logWriter        -> write build logs
echo "Granting roles/storage.objectViewer on gs://$BUCKET only"
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member="serviceAccount:$BUILD_SA_EMAIL" \
  --role="roles/storage.objectViewer" > /dev/null

echo "Granting roles/artifactregistry.writer on $REPO only"
gcloud artifacts repositories add-iam-policy-binding "$REPO" \
  --location="$REGION" --project="$PROJECT_ID" \
  --member="serviceAccount:$BUILD_SA_EMAIL" \
  --role="roles/artifactregistry.writer" > /dev/null

echo "Granting roles/logging.logWriter to $BUILD_SA_NAME"
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$BUILD_SA_EMAIL" \
  --role="roles/logging.logWriter" \
  --condition=None > /dev/null 2>&1 \
  || echo "  Not allowed to grant roles/logging.logWriter (needs Project IAM Admin). Ask the project owner."

echo ""
echo "Setup complete."
echo "  Bucket:          gs://$BUCKET"
echo "  Docker repo:     $REGION-docker.pkg.dev/$PROJECT_ID/$REPO"
echo "  Service account: $SA_EMAIL"
echo "  Build service account: $BUILD_SA_EMAIL"
