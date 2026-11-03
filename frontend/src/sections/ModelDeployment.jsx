import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import { getDeployments } from '../api.js'
import DeploymentCostTable from './DeploymentCostTable.jsx'
import DeploymentTable from './DeploymentTable.jsx'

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

  // Fetch the endpoints. Only sets state after the request finishes, so it is safe to call from useEffect.
  function loadDeployments() {
    getDeployments()
      .then((data) => setDeployments(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }

  // Refresh button: show the spinner and clear any old error, then fetch again.
  function handleRefresh() {
    setLoading(true)
    setError(null)
    loadDeployments()
  }

  // Load the dashboard once when the section opens.
  useEffect(() => {
    loadDeployments()
  }, [])

  return (
    <>
      <Typography variant="h4" gutterBottom>
        Model Deployment
      </Typography>
      {/* Piece 6: the deploy form goes here, above the dashboard. */}
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 2 }}>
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
