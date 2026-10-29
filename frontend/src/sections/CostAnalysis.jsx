import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import CircularProgress from '@mui/material/CircularProgress'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { getCostTrends, getPipelines, getRunCost } from '../api.js'
import CostBreakdown from './CostBreakdown.jsx'
import CostTrends from './CostTrends.jsx'

// 0.0703248 -> "$0.0703", 3.53016 INR -> "₹3.5302". Four decimals because one run costs only a few cents.
// signed = true adds "+" to positive values (for Difference). The browser's own formatter
// puts the minus sign and currency symbol in the right place ("-$0.0058", not "$-0.0058").
// Moves to format.js when a second section (Module 5 deployment cost) needs it.
function formatCost(value, currency, signed = false) {
  if (value === null || value === undefined) return 'Not available'
  return new Intl.NumberFormat(undefined, {
    style: 'currency',
    currency,
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
    signDisplay: signed ? 'exceptZero' : 'auto',
  }).format(value)
}

function RunPicker({ runs, selectedJobId, onChange, disabled }) {
  return (
    <TextField
      select
      size="small"
      label="Pipeline run"
      value={selectedJobId}
      onChange={(event) => onChange(event.target.value)}
      // Disabled while a cost is loading, so a slow answer for an old run
      // can never overwrite the cost of a newer one.
      disabled={disabled}
      sx={{ minWidth: 420, mb: 2 }}
    >
      {runs.map((run) => (
        <MenuItem key={run.job_id} value={run.job_id}>
          {`${run.job_id} (${run.status})`}
        </MenuItem>
      ))}
    </TextField>
  )
}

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
      <CostBreakdown cost={cost} formatCost={formatCost} />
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
      <CostTrends trends={trends} error={trendsError} formatCost={formatCost} />
    </>
  )
}

export default CostAnalysis
