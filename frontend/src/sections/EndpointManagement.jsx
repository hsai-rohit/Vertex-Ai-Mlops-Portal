import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import { deleteEndpoint, getDeployments, getDeploymentStatus, undeployModel } from '../api.js'
import ConfirmDialog from './ConfirmDialog.jsx'
import EndpointActionStatus from './EndpointActionStatus.jsx'
import EndpointDetails from './EndpointDetails.jsx'
import EndpointTable from './EndpointTable.jsx'

// An undeploy takes a few minutes, so checking every 15 s is often enough (same as a deploy).
const POLL_MS = 15000

// The deployments list has one row per deployed model; this makes one entry per endpoint,
// in the order the endpoints first appear.
function groupByEndpoint(rows, endpointCosts) {
  const endpoints = []
  for (const row of rows) {
    let endpoint = endpoints.find((entry) => entry.endpoint_id === row.endpoint_id)
    if (!endpoint) {
      const cost = endpointCosts.find((entry) => entry.endpoint_id === row.endpoint_id)
      endpoint = {
        endpoint_name: row.endpoint_name,
        endpoint_id: row.endpoint_id,
        region: row.region,
        models: [],
        hourly_cost: cost ? cost.hourly_cost : null,
      }
      endpoints.push(endpoint)
    }
    // An empty endpoint's row has no deployed model, so it adds nothing here.
    if (row.deployed_model_id) endpoint.models.push(row)
  }
  for (const endpoint of endpoints) {
    endpoint.status = endpoint.models.length > 0 ? 'DEPLOYED' : 'NO MODEL DEPLOYED'
  }
  return endpoints
}

// Spinner, error, empty message or the table - whichever fits the current state.
function EndpointsContent({ endpoints, currency, loading, error, onDetails }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  if (endpoints.length === 0) return <Typography>No endpoints. Deploy a model in Model Deployment.</Typography>
  return <EndpointTable endpoints={endpoints} currency={currency} onDetails={onDetails} />
}

function EndpointManagement() {
  const [deployments, setDeployments] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [selectedEndpointId, setSelectedEndpointId] = useState(null)
  const [confirm, setConfirm] = useState(null) // {action, endpoint, model} while the confirmation is open
  const [busy, setBusy] = useState(false)
  const [confirmError, setConfirmError] = useState(null)
  const [pending, setPending] = useState(null) // the started undeploy being polled
  const [elapsedSeconds, setElapsedSeconds] = useState(0)
  const [lastResult, setLastResult] = useState(null)
  const [actionError, setActionError] = useState(null)

  // Same list as Model Deployment (GET /api/deployments). Only sets state after the request
  // finishes, so it is safe to call from useEffect.
  function loadEndpoints() {
    getDeployments()
      .then((data) => setDeployments(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }

  // Refresh button: show the spinner and clear any old error, then fetch again.
  function handleRefresh() {
    setLoading(true)
    setError(null)
    loadEndpoints()
  }

  // Load the endpoints once, when the section first opens.
  useEffect(() => {
    loadEndpoints()
  }, [])

  function openConfirm(action, endpoint, model) {
    setConfirmError(null)
    setConfirm({ action, endpoint, model })
  }

  // Both dialogs close once an action has started; its progress shows on the page.
  function closeDialogs() {
    setConfirm(null)
    setSelectedEndpointId(null)
  }

  function handleConfirm(confirmName) {
    setBusy(true)
    setConfirmError(null)
    setLastResult(null)
    setActionError(null)
    const { action, endpoint, model } = confirm
    const request = action === 'undeploy'
      ? undeployModel(endpoint.endpoint_id, model.deployed_model_id, confirmName)
      : deleteEndpoint(endpoint.endpoint_id, confirmName)
    request
      .then((data) => {
        closeDialogs()
        if (action === 'undeploy') {
          setElapsedSeconds(0)
          setPending({ ...data, startedAt: Date.now() })
          return
        }
        setLastResult(`Deleted endpoint ${data.endpoint_name}.`)
        loadEndpoints()
      })
      // A failed start (e.g. the backend's 400 / 409) stays inside the confirmation dialog.
      .catch((err) => setConfirmError(err.message))
      .finally(() => setBusy(false))
  }

  // While an undeploy is pending, ask the backend every 15 s whether it has finished.
  // Undeploy operations have the same name shape as deploy ones, so the same status route works.
  useEffect(() => {
    if (!pending) return undefined
    const timer = setInterval(() => {
      setElapsedSeconds(Math.round((Date.now() - pending.startedAt) / 1000))
      getDeploymentStatus(pending.endpoint_id, pending.operation_id)
        .then((status) => {
          if (!status.done) return
          setPending(null)
          if (status.error) {
            setActionError(`Undeploy failed: ${status.error}`)
            return
          }
          const model = `${pending.model_name} v${pending.model_version}`
          setLastResult(`Undeployed ${model} from ${pending.endpoint_name}. It no longer costs money.`)
          loadEndpoints()
        })
        .catch((err) => {
          setPending(null)
          setActionError(`Could not read the undeploy status: ${err.message}. It may still be running; use Refresh later.`)
        })
    }, POLL_MS)
    // Stops the timer when the undeploy finishes or the user leaves the section.
    return () => clearInterval(timer)
  }, [pending])

  // Worked out on every render, so it never gets out of date.
  const endpoints = deployments ? groupByEndpoint(deployments.deployments, deployments.endpoint_costs) : []

  return (
    <>
      <Typography variant="h4" gutterBottom>
        Endpoint Management
      </Typography>
      {deployments && (
        <Typography color="text.secondary" gutterBottom>
          Endpoints in {deployments.region}. Open one to see its deployed models, traffic and active predictions.
        </Typography>
      )}
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 2 }}>
        <Button variant="outlined" onClick={handleRefresh} disabled={loading}>
          Refresh
        </Button>
        <Typography variant="body2" color="text.secondary">
          Vertex AI can take 1-2 minutes to show a new or deleted endpoint.
        </Typography>
      </Box>
      <EndpointActionStatus pending={pending} elapsedSeconds={elapsedSeconds} result={lastResult} error={actionError} />
      <EndpointsContent
        endpoints={endpoints}
        currency={deployments ? deployments.currency : 'USD'}
        loading={loading}
        error={error}
        onDetails={setSelectedEndpointId}
      />
      {/* key: a different endpoint gets a fresh dialog with its own loading state. */}
      {selectedEndpointId && (
        <EndpointDetails
          key={selectedEndpointId}
          endpointId={selectedEndpointId}
          currency={deployments.currency}
          onClose={() => setSelectedEndpointId(null)}
          onUndeploy={(endpoint, model) => openConfirm('undeploy', endpoint, model)}
          onDelete={(endpoint) => openConfirm('delete', endpoint, null)}
          // One destructive action at a time.
          actionsDisabled={pending !== null}
        />
      )}
      {/* key: the typed name starts empty for every new confirmation. */}
      {confirm && (
        <ConfirmDialog
          key={`${confirm.action}-${confirm.endpoint.endpoint_id}-${confirm.model ? confirm.model.deployed_model_id : ''}`}
          action={confirm.action}
          endpoint={confirm.endpoint}
          model={confirm.model}
          busy={busy}
          error={confirmError}
          onCancel={() => setConfirm(null)}
          onConfirm={handleConfirm}
        />
      )}
    </>
  )
}

export default EndpointManagement
