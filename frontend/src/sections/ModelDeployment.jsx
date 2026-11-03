import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import { getDeploymentOptions, getDeployments, getDeploymentStatus, startDeployment } from '../api.js'
import DeploymentCostTable from './DeploymentCostTable.jsx'
import DeploymentForm from './DeploymentForm.jsx'
import DeploymentTable from './DeploymentTable.jsx'
import DeployProgress from './DeployProgress.jsx'

// A deploy takes 10-20 minutes, so checking every 15 s is often enough.
const POLL_MS = 15000
// Number inputs give text; these fields are sent to the backend as numbers.
const NUMBER_FIELDS = [
  'min_replica_count', 'max_replica_count', 'target_cpu_utilization', 'accelerator_count', 'traffic_percentage',
]

// The version with alias "default" (what Vertex serves by default), else the newest one.
function defaultVersion(model) {
  const marked = model.versions.find((version) => version.version_aliases.includes('default'))
  return (marked || model.versions[model.versions.length - 1]).version_id
}

// Starting values of the deploy form (same keys the backend's POST /api/deployments reads).
function defaultForm(options) {
  const model = options.models[0] // undefined when nothing is registered yet
  return {
    model_name: model ? model.model_name : '',
    version_id: model ? defaultVersion(model) : '',
    endpoint_name: model ? `${model.model_name}-endpoint` : '',
    region: options.region,
    machine_type: options.machine_types[0].name,
    min_replica_count: 1,
    max_replica_count: 1,
    autoscaling: false,
    target_cpu_utilization: 60,
    accelerator_type: '',
    accelerator_count: 0,
    traffic_percentage: 100,
    service_account: options.default_service_account,
    log_requests: false,
  }
}

// The form after one field changes, plus the rules that keep it consistent.
function changedForm(form, name, value, options) {
  const next = { ...form, [name]: NUMBER_FIELDS.includes(name) ? Number(value) : value }
  if (name === 'model_name') {
    const model = options.models.find((entry) => entry.model_name === value)
    next.version_id = defaultVersion(model)
    next.endpoint_name = `${value}-endpoint`
  }
  // Without autoscaling Vertex runs a fixed number of replicas, so max is always min.
  if (!next.autoscaling) next.max_replica_count = next.min_replica_count
  // With autoscaling on, Max must be greater than Min, so switching it on starts one above Min.
  if (name === 'autoscaling' && value && next.max_replica_count <= next.min_replica_count) {
    next.max_replica_count = next.min_replica_count + 1
  }
  if (name === 'accelerator_type') next.accelerator_count = value ? options.accelerator_counts[0] : 0
  return next
}

// Spinner, error, empty message or the two tables - whichever fits the current state.
function DeploymentsContent({ deployments, loading, error }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  if (deployments.deployments.length === 0) {
    return <Typography>No endpoints in {deployments.region} yet</Typography>
  }
  return (
    <>
      <DeploymentTable rows={deployments.deployments} />
      <Typography variant="h6" gutterBottom sx={{ mt: 4 }}>
        Deployment cost
      </Typography>
      <DeploymentCostTable
        endpointCosts={deployments.endpoint_costs}
        region={deployments.region}
        currency={deployments.currency}
      />
    </>
  )
}

function ModelDeployment() {
  const [deployments, setDeployments] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [options, setOptions] = useState(null)
  const [optionsLoading, setOptionsLoading] = useState(true)
  const [optionsError, setOptionsError] = useState(null)
  const [form, setForm] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [pending, setPending] = useState(null) // the started deployment being polled
  const [elapsedSeconds, setElapsedSeconds] = useState(0)
  const [result, setResult] = useState(null)
  const [deployError, setDeployError] = useState(null)

  // Fetch the endpoints. Only sets state after the request finishes, so it is safe to call from useEffect.
  function loadDeployments() {
    getDeployments()
      .then((data) => setDeployments(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }

  // Fetch the form's choices and fill in the starting values (same "after the request" rule).
  function loadOptions() {
    getDeploymentOptions()
      .then((data) => {
        setOptions(data)
        setForm(defaultForm(data))
      })
      .catch((err) => setOptionsError(err.message))
      .finally(() => setOptionsLoading(false))
  }

  // Refresh button: show the spinner and clear any old error, then fetch again.
  function handleRefresh() {
    setLoading(true)
    setError(null)
    loadDeployments()
  }

  // Load the dashboard and the form's choices once when the section opens.
  useEffect(() => {
    loadDeployments()
    loadOptions()
  }, [])

  function updateField(name, value) {
    setForm(changedForm(form, name, value, options))
  }

  function handleDeploy() {
    setResult(null)
    setDeployError(null)
    setSubmitting(true)
    startDeployment(form)
      .then((data) => {
        setElapsedSeconds(0)
        setPending({ ...data, startedAt: Date.now() })
        // A new endpoint shows up as NO MODEL DEPLOYED until the model is ready.
        loadDeployments()
      })
      .catch((err) => setDeployError(err.message))
      .finally(() => setSubmitting(false))
  }

  // While a deployment is pending, ask the backend every 15 s whether it has finished.
  useEffect(() => {
    if (!pending) return undefined
    const timer = setInterval(() => {
      setElapsedSeconds(Math.round((Date.now() - pending.startedAt) / 1000))
      getDeploymentStatus(pending.endpoint_id, pending.operation_id)
        .then((status) => {
          if (!status.done) return
          setPending(null)
          if (status.error) {
            setDeployError(`Deployment failed: ${status.error}`)
            return
          }
          setResult(pending)
          loadDeployments()
        })
        .catch((err) => {
          setPending(null)
          const message = `Could not read the deployment status: ${err.message}.`
          setDeployError(`${message} The deployment may still be running; use Refresh later.`)
        })
    }, POLL_MS)
    // Stops the timer when the deployment finishes or the user leaves the section.
    return () => clearInterval(timer)
  }, [pending])

  return (
    <>
      <Typography variant="h4" gutterBottom>
        Model Deployment
      </Typography>
      <Typography variant="h6" gutterBottom>
        Deploy a model
      </Typography>
      {optionsLoading && <CircularProgress />}
      {optionsError && <Alert severity="error" sx={{ mb: 2 }}>{optionsError}</Alert>}
      {form && (
        <DeploymentForm
          form={form}
          options={options}
          onChange={updateField}
          onSubmit={handleDeploy}
          disabled={submitting || pending !== null || optionsLoading}
        />
      )}
      <DeployProgress pending={pending} elapsedSeconds={elapsedSeconds} result={result} error={deployError} />
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mt: 4, mb: 2 }}>
        <Typography variant="h6">Deployment dashboard</Typography>
        <Button variant="outlined" onClick={handleRefresh} disabled={loading}>
          Refresh
        </Button>
      </Box>
      <DeploymentsContent deployments={deployments} loading={loading} error={error} />
    </>
  )
}

export default ModelDeployment
