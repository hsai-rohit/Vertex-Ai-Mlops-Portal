#!/bin/bash
# setup.sh - one-time Google Cloud setup for the MLOps portal.
# Creates everything the portal and the sample pipeline need.
# Safe to run again: it skips anything that already exists.
#
# Before running:  gcloud auth login
# Run with:        bash setup.sh

set -e   # stop at the first error, so we never continue half-configured

# ---------- 1. Settings (change these to switch projects) ----------
PROJECT_ID="project-fb1b6084-f1bf-4864-bbe"
REGION="asia-south1"
BUCKET="${PROJECT_ID}-mlops"            # project ID makes the name globally unique
REPO="mlops-repo"                       # Artifact Registry (Docker images)
SA_NAME="mlops-pipeline-sa"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud config set project "$PROJECT_ID"

# ---------- 2. Turn on the Google Cloud APIs we use ----------
# The 7 APIs from the access request, plus the IAM API (needed to create
# the service account ourselves on the trial project).
echo "Enabling APIs (can take a minute)..."
gcloud services enable \
  aiplatform.googleapis.com \
  storage.googleapis.com \
  bigquery.googleapis.com \
  logging.googleapis.com \
  artifactregistry.googleapis.com \
  compute.googleapis.com \
  cloudbuild.googleapis.com \
  iam.googleapis.com

# ---------- 3. Cloud Storage bucket (pipeline files + model artifacts) ----------
if gcloud storage buckets describe "gs://$BUCKET" > /dev/null 2>&1; then
  echo "Bucket gs://$BUCKET already exists, skipping"
else
  gcloud storage buckets create "gs://$BUCKET" \
    --location="$REGION" \
    --default-storage-class=STANDARD \
    --uniform-bucket-level-access
fi

# ---------- 4. Artifact Registry repo (custom prediction images, Module 4) ----------
if gcloud artifacts repositories describe "$REPO" --location="$REGION" > /dev/null 2>&1; then
  echo "Repository $REPO already exists, skipping"
else
  gcloud artifacts repositories create "$REPO" \
    --repository-format=docker \
    --location="$REGION" \
    --description="Docker images for the MLOps portal"
fi

# ---------- 5. Service account that pipelines and endpoints run as ----------
if gcloud iam service-accounts describe "$SA_EMAIL" > /dev/null 2>&1; then
  echo "Service account $SA_NAME already exists, skipping"
else
  gcloud iam service-accounts create "$SA_NAME" \
    --display-name="MLOps pipeline service account"
  echo "Waiting 15 seconds for the new service account to be visible..."
  sleep 15
fi

# Least privilege: only the roles a pipeline step actually needs.
#   aiplatform.user       -> run Vertex AI jobs
#   storage.objectAdmin   -> read/write files in the bucket
#   logging.logWriter     -> write logs (our logging SDK)
#   artifactregistry.reader -> pull our Docker images
for ROLE in roles/aiplatform.user roles/storage.objectAdmin \
            roles/logging.logWriter roles/artifactregistry.reader; do
  echo "Granting $ROLE to $SA_NAME"
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:$SA_EMAIL" \
    --role="$ROLE" \
    --condition=None > /dev/null   # no time/resource conditions; hide the long output
done

echo ""
echo "Setup complete."
echo "  Bucket:          gs://$BUCKET"
echo "  Docker repo:     $REGION-docker.pkg.dev/$PROJECT_ID/$REPO"
echo "  Service account: $SA_EMAIL"
