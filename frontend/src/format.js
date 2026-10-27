// Shared display helpers used by several sections.

// The backend sends UTC times; the browser shows them in the user's own time zone.
export function formatTime(isoString) {
  if (!isoString) return '-'
  return new Date(isoString).toLocaleString()
}

// 411 -> "6m 51s", 3720 -> "1h 2m". Long runs drop the seconds to stay short.
export function formatDuration(seconds) {
  if (seconds === null || seconds === undefined) return '-'
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  const secs = seconds % 60
  if (hours > 0) return `${hours}h ${minutes}m`
  return `${minutes}m ${secs}s`
}

// { app: 'portal', pipeline: 'demo' } -> "app=portal, pipeline=demo"
export function formatLabels(labels) {
  const pairs = Object.entries(labels || {}).map(([key, value]) => `${key}=${value}`)
  if (pairs.length === 0) return '-'
  return pairs.join(', ')
}
