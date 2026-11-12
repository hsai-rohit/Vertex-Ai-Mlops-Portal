import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import { getCostPerPipeline, getCostTrends, getPipelines, getRunCost } from '../api.js'
import CostBreakdown from './CostBreakdown.jsx'
import CostPerPipeline from './CostPerPipeline.jsx'
import CostTrends from './CostTrends.jsx'
import RunPicker from './RunPicker.jsx'

// Spinner, error, empty message or the cost - whichever fits the current state.
function CostContent({ runs, loading, error, cost }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  if (runs.length === 0) return <Typography>No pipeline runs yet</Typography>
  if (!cost) return null
  return (
    <>
      {!cost.billing_export_configured && (
        <Alert severity="info" sx={{ mb: 2 }}>
          Billing export not configured, so estimated cost is shown (PRD Approach 2).
        </Alert>
      )}
      <CostBreakdown cost={cost} />
    </>
  )
}

function CostAnalysis() {
  const [runs, setRuns] = useState([])
  const [runsLoading, setRunsLoading] = useState(true)
  const [selectedJobId, setSelectedJobId] = useState('')
  const [cost, setCost] = useState(null)
  const [costLoading, setCostLoading] = useState(false)
  const [error, setError] = useState(null)
  // Trends cover all runs, so they have their own state: a trends error never hides the run cost.
  const [trends, setTrends] = useState(null)
  const [trendsError, setTrendsError] = useState(null)
  // Estimated cost per pipeline (Part 9c): also covers all runs, so it has its own state too.
  const [perPipeline, setPerPipeline] = useState(null)
  const [perPipelineError, setPerPipelineError] = useState(null)

  // Called from the run picker (and once after the runs load), never directly in useEffect.
  // Clears the old cost first, so the screen never shows one run's name with another's cost.
  function loadCost(jobId) {
    setSelectedJobId(jobId)
    setCost(null)
    setError(null)
    setCostLoading(true)
    getRunCost(jobId)
      .then((data) => setCost(data))
      .catch((err) => setError(err.message))
      .finally(() => setCostLoading(false))
  }

  // Load the runs once. State is only set after the request finishes
  // (same pattern as PipelineDashboard), so it is safe inside useEffect.
  useEffect(() => {
    getPipelines()
      .then((data) => {
        setRuns(data)
        // The list is newest first, so show the newest run's cost straight away.
        if (data.length > 0) loadCost(data[0].job_id)
      })
      .catch((err) => setError(err.message))
      .finally(() => setRunsLoading(false))
    // Trends don't depend on the selected run, so they load once, separately.
    getCostTrends()
      .then((data) => setTrends(data))
      .catch((err) => setTrendsError(err.message))
    // Read from the local run database, so it needs no Vertex AI call and no billing export.
    getCostPerPipeline()
      .then((data) => setPerPipeline(data))
      .catch((err) => setPerPipelineError(err.message))
  }, [])

  return (
    <>
      <Typography variant="h4" gutterBottom>
        Cost Analysis
      </Typography>
      {runs.length > 0 && (
        <RunPicker
          runs={runs}
          selectedJobId={selectedJobId}
          onChange={loadCost}
          disabled={costLoading}
        />
      )}
      <CostContent
        runs={runs}
        loading={runsLoading || costLoading}
        error={error}
        cost={cost}
      />
      <CostPerPipeline data={perPipeline} error={perPipelineError} />
      <CostTrends trends={trends} error={trendsError} />
    </>
  )
}

export default CostAnalysis
