// Display only: the progress, success or error of a deployment. Polling stays in ModelDeployment.jsx.
import Alert from '@mui/material/Alert'
import LinearProgress from '@mui/material/LinearProgress'
import { formatDuration } from '../format.js'

// {"3001": 40, "3002": 10, "0": 50} -> "3001: 40%, 3002: 10%, this model: 50%".
// JavaScript lists number-like keys first in number order, so "0" (the new model) is added last by hand.
function splitText(trafficSplit) {
  const parts = []
  for (const [id, percent] of Object.entries(trafficSplit)) {
    if (id !== '0') parts.push(`${id}: ${percent}%`)
  }
  parts.push(`this model: ${trafficSplit['0']}%`)
  return parts.join(', ')
}

function DeployProgress({ pending, elapsedSeconds, result, error }) {
  return (
    <>
      {pending && (
        <Alert severity="info" sx={{ mb: 2 }}>
          Deploying {pending.model_name} version {pending.version_id} to {pending.endpoint_name} (
          {pending.endpoint_created ? 'new endpoint' : 'existing endpoint'}). {formatDuration(elapsedSeconds)} so far;
          Vertex AI usually needs 10-20 minutes. You can leave this page and use Refresh later.
          <br />
          Traffic split: {splitText(pending.traffic_split)}
          <br />
          Request-response logging: {pending.request_response_logging ? 'On' : 'Off'}
          <LinearProgress sx={{ mt: 1 }} />
        </Alert>
      )}
      {result && (
        <Alert severity="success" sx={{ mb: 2 }}>
          Deployed {result.model_name} version {result.version_id} to {result.endpoint_name}. It is billed every hour
          until it is undeployed.
        </Alert>
      )}
      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
    </>
  )
}

export default DeployProgress
