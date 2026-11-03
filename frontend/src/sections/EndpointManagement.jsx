import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import { getDeployments } from '../api.js'
import EndpointDetails from './EndpointDetails.jsx'
import EndpointTable from './EndpointTable.jsx'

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
        />
      )}
    </>
  )
}

export default EndpointManagement
