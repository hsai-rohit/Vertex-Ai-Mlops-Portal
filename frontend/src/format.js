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

// 0.0703248 -> "$0.0703", 3.53016 INR -> "₹3.5302". Four decimals because one run costs only a few cents.
// signed = true adds "+" to positive values (for Difference). The browser's own formatter
// puts the minus sign and currency symbol in the right place ("-$0.0058", not "$-0.0058").
// Shared by Cost Analysis and Model Deployment.
export function formatCost(value, currency, signed = false) {
  if (value === null || value === undefined) return 'Not available'
  return new Intl.NumberFormat(undefined, {
    style: 'currency',
    currency,
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
    signDisplay: signed ? 'exceptZero' : 'auto',
  }).format(value)
}

// An empty endpoint has no model, version or machine; show "-" instead of a blank cell.
// Shared by Model Deployment and Endpoint Management.
export function orDash(value) {
  return value === null || value === undefined ? '-' : value
}

// "n1-standard-4 + 1 NVIDIA_TESLA_T4", or just the machine type when there is no accelerator.
export function machineText(row) {
  if (!row.accelerator_type) return orDash(row.machine_type)
  return `${row.machine_type} + ${row.accelerator_count} ${row.accelerator_type}`
}

// {"3001": 80, "3002": 20} -> "3001: 80%, 3002: 20%"; emptyText when the split is empty.
// Used by the endpoint details, the confirmation dialog and the undeploy progress.
export function formatSplit(trafficSplit, emptyText) {
  const parts = Object.entries(trafficSplit).map(([id, percent]) => `${id}: ${percent}%`)
  return parts.length === 0 ? emptyText : parts.join(', ')
}
