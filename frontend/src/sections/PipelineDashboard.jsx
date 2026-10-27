import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Chip from '@mui/material/Chip'
import CircularProgress from '@mui/material/CircularProgress'
import Paper from '@mui/material/Paper'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { getPipelines } from '../api.js'

// The backend sends UTC times; the browser shows them in the user's own time zone.
function formatTime(isoString) {
  if (!isoString) return '-'
  return new Date(isoString).toLocaleString()
}

// 411 -> "6m 51s", 3720 -> "1h 2m". Long runs drop the seconds to stay short.
function formatDuration(seconds) {
  if (seconds === null || seconds === undefined) return '-'
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  const secs = seconds % 60
  if (hours > 0) return `${hours}h ${minutes}m`
  return `${minutes}m ${secs}s`
}

// { app: 'portal', pipeline: 'demo' } -> "app=portal, pipeline=demo"
function formatLabels(labels) {
  const pairs = Object.entries(labels || {}).map(([key, value]) => `${key}=${value}`)
  if (pairs.length === 0) return '-'
  return pairs.join(', ')
}

// MUI colour for each status; any status not listed here stays grey.
const STATUS_COLORS = {
  SUCCEEDED: 'success',
  FAILED: 'error',
  RUNNING: 'info',
  CANCELLED: 'warning',
  CANCELLING: 'warning',
}

function StatusChip({ status }) {
  return <Chip label={status || '-'} color={STATUS_COLORS[status] || 'default'} size="small" />
}

// One entry per table column, in PRD order. Header and cells are both built from this list.
const COLUMNS = [
  { label: 'Pipeline Name', render: (run) => run.pipeline_name },
  { label: 'Run ID', render: (run) => run.run_id },
  { label: 'Job ID', render: (run) => run.job_id },
  { label: 'Status', render: (run) => <StatusChip status={run.status} /> },
  { label: 'Creation Time', render: (run) => formatTime(run.create_time) },
  { label: 'Start Time', render: (run) => formatTime(run.start_time) },
  { label: 'End Time', render: (run) => formatTime(run.end_time) },
  { label: 'Duration', render: (run) => formatDuration(run.duration_seconds) },
  { label: 'Template Name', render: (run) => run.template_name },
  { label: 'Region', render: (run) => run.region },
  { label: 'Trigger Type', render: (run) => run.trigger_type },
  { label: 'Labels', render: (run) => formatLabels(run.labels) },
  { label: 'Service Account', render: (run) => run.service_account },
  { label: 'Project ID', render: (run) => run.project_id },
]

function PipelineTable({ runs }) {
  return (
    // Paper container scrolls sideways; nowrap keeps each cell on one line.
    <TableContainer component={Paper}>
      <Table size="small" sx={{ whiteSpace: 'nowrap' }}>
        <TableHead>
          <TableRow>
            {COLUMNS.map((column) => (
              <TableCell key={column.label}>{column.label}</TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {runs.map((run) => (
            <TableRow key={run.job_id}>
              {COLUMNS.map((column) => (
                <TableCell key={column.label}>{column.render(run)}</TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

// Spinner, error, empty message or the table - whichever fits the current state.
function PipelineContent({ runs, loading, error }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  if (runs.length === 0) return <Typography>No pipeline runs found</Typography>
  return <PipelineTable runs={runs} />
}

function PipelineDashboard() {
  const [runs, setRuns] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // Load the runs once, when the section first opens.
  useEffect(() => {
    getPipelines()
      .then((data) => setRuns(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  return (
    <>
      <Typography variant="h4" gutterBottom>
        Pipeline Dashboard
      </Typography>
      {runs.length > 0 && <Typography gutterBottom>Pipeline runs found: {runs.length}</Typography>}
      <PipelineContent runs={runs} loading={loading} error={error} />
    </>
  )
}

export default PipelineDashboard
