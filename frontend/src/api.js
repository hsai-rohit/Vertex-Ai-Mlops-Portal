// All calls to the backend live in this file.

// Return a response's JSON, or throw an Error with the backend's message.
// fetch() does not fail on HTTP errors (like 500), so we check response.ok ourselves.
async function readJson(response, path) {
  if (!response.ok) {
    let message = `Request to ${path} failed with status ${response.status}`
    // FastAPI puts our error message (e.g. the 502 from Vertex AI) in "detail".
    try {
      const body = await response.json()
      if (body.detail) message = body.detail
    } catch {
      // Body was not JSON (e.g. backend is down): keep the default message.
    }
    throw new Error(message)
  }
  return response.json()
}

// Fetch a backend path and return its JSON.
export async function getJson(path) {
  const response = await fetch(path)
  return readJson(response, path)
}

// Send a form (fields and files) to a backend path and return its JSON.
// No Content-Type header: the browser sets the multipart boundary itself.
export async function postForm(path, formData) {
  const response = await fetch(path, { method: 'POST', body: formData })
  return readJson(response, path)
}

// Backend status plus project ID and region from config.yaml.
export function getHealth() {
  return getJson('/api/health')
}

// All Vertex AI pipeline runs, newest first (Module 1).
export function getPipelines() {
  return getJson('/api/pipelines')
}

// One pipeline run's tasks, parameters and Cloud Logging links (Module 1 details).
// encodeURIComponent keeps the URL valid whatever characters the Job ID has.
export function getPipelineDetails(jobId) {
  return getJson(`/api/pipelines/${encodeURIComponent(jobId)}`)
}

// Estimated cost of one pipeline run, plus the actual cost if there is a billing export (Module 2).
export function getRunCost(jobId) {
  return getJson(`/api/costs/${encodeURIComponent(jobId)}`)
}

// Daily and monthly cost trend and cost per pipeline, for all runs (Module 2, billing export).
export function getCostTrends() {
  return getJson('/api/cost-trends')
}

// One run's recent Cloud Logging entries (oldest first) and a link to Cloud Logging (Module 3).
export function getRunLogs(jobId) {
  return getJson(`/api/logs/${encodeURIComponent(jobId)}`)
}

// Registered models, one row per model with its newest version (Module 4).
export function getModels() {
  return getJson('/api/models')
}

// Register one model file with its metadata (Module 4, Method 1).
export function registerModel(formData) {
  return postForm('/api/models', formData)
}

// Register a model with a custom predictor (Module 4, Method 2).
export function registerCustomModel(formData) {
  return postForm('/api/models/custom', formData)
}

// Deployed endpoints with one row per deployed model, plus the estimated cost per endpoint (Module 5).
export function getDeployments() {
  return getJson('/api/deployments')
}
