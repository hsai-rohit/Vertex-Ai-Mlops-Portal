# MLOps Portal: one container that serves the built React app and the FastAPI API on port 8080.
#
# config.yaml is NOT in the image: it is mounted at run time to /app/config.yaml,
# so the same image works in mock mode and with real settings.
# Credentials are never in the image either:
#   - local run: mount your ADC file read-only and point GOOGLE_APPLICATION_CREDENTIALS at it
#   - Cloud Run: the service's attached service account is used automatically
#
# Build: docker build -t mlops-portal .
# Mock:  docker run --rm -p 127.0.0.1:8080:8080 -v "$PWD/config.mock.yaml:/app/config.yaml:ro" mlops-portal
# Real:  docker run --rm -p 127.0.0.1:8080:8080 -v "$PWD/config.yaml:/app/config.yaml:ro" -v "$HOME/.config/gcloud/application_default_credentials.json:/adc.json:ro" -e GOOGLE_APPLICATION_CREDENTIALS=/adc.json mlops-portal

# --- Stage 1: build the React app (Node is only needed here, not in the final image) ---
FROM node:22-slim AS frontend
WORKDIR /app/frontend
# Copy package files first so the npm ci layer is cached when only source code changes
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- Stage 2: Python image that runs the API and serves the built app ---
# Same Python version as the laptop .venv
FROM python:3.11-slim
# No .pyc files in the image; print logs straight away (no buffering)
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Install requirements before copying code, so this layer is cached when only code changes
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Backend code, plus the built frontend from stage 1 (main.py serves frontend/dist)
COPY backend/ backend/
# serving/server.py is read at run time: custom_image.build_context copies it into every Method 2 image
COPY serving/ serving/
COPY --from=frontend /app/frontend/dist frontend/dist

# Run as non-root; UID 1000 matches the laptop user, so a mounted ADC file with 600 permissions stays readable
RUN useradd --uid 1000 --create-home app
USER app

# Start from backend/, like uvicorn on the laptop
WORKDIR /app/backend
EXPOSE 8080
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
