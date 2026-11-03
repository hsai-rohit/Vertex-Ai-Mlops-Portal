// Display only: the progress, success or error of an undeploy or delete. Polling stays in EndpointManagement.jsx.
import Alert from '@mui/material/Alert'
import LinearProgress from '@mui/material/LinearProgress'
import { formatDuration, formatSplit } from '../format.js'

function EndpointActionStatus({ pending, elapsedSeconds, result, error }) {
  return (
    <>
      {pending && (
        <Alert severity="info" sx={{ mb: 2 }}>
          Undeploying {pending.model_name} v{pending.model_version} from {pending.endpoint_name}...{' '}
          {formatDuration(elapsedSeconds)} so far; Vertex AI usually needs a few minutes.
          <br />
          Traffic now: {formatSplit(pending.traffic_split, 'none')}
          <LinearProgress sx={{ mt: 1 }} />
        </Alert>
      )}
      {result && (
        <Alert severity="success" sx={{ mb: 2 }}>
          {result}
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

export default EndpointActionStatus
