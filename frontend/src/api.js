// All calls to the backend live in this file.

// Fetch a backend path and return its JSON.
// fetch() does not fail on HTTP errors (like 500), so we check response.ok ourselves.
export async function getJson(path) {
  const response = await fetch(path)
  if (!response.ok) {
    throw new Error(`Request to ${path} failed with status ${response.status}`)
  }
  return response.json()
}

// Backend status plus project ID and region from config.yaml.
export function getHealth() {
  return getJson('/api/health')
}
