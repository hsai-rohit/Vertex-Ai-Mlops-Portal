import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import CircularProgress from '@mui/material/CircularProgress'
import MenuItem from '@mui/material/MenuItem'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { getPipelines } from '../api.js'
import { formatDuration, formatLabels, formatTime } from '../format.js'

// Vertex AI pipeline states for the Status filter. The backend strips the
// "PIPELINE_STATE_" prefix, so these match the status values it sends.
const STATUSES = ['PENDING', 'QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLING', 'CANCELLED', 'PAUSED']

// Keep runs whose name contains the search text (any case) and whose status matches.
// 'ALL' means no status filter.
function filterRuns(runs, searchText, status) {
  const search = searchText.trim().toLowerCase()
  return runs.filter((run) => {
    const name = (run.pipeline_name || '').toLowerCase()
    const nameMatches = name.includes(search)
    const statusMatches = status === 'ALL' || run.status === status
    return nameMatches && statusMatches
  })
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

// Controls above the table. Shown in every state so Refresh can retry after an error.
function PipelineToolbar({ searchText, onSearchTextChange, status, onStatusChange, loading, onRefresh }) {
  return (
    <Stack direction="row" spacing={2} sx={{ flexWrap: 'wrap', alignItems: 'center', mb: 2 }}>
      <TextField
        size="small"
        label="Search pipeline name"
        value={searchText}
        onChange={(event) => onSearchTextChange(event.target.value)}
      />
      <TextField
        select
        size="small"
        label="Status"
        value={status}
        onChange={(event) => onStatusChange(event.target.value)}
        sx={{ minWidth: 150 }}
      >
        <MenuItem value="ALL">All</MenuItem>
        {STATUSES.map((name) => (
          <MenuItem key={name} value={name}>
            {name}
          </MenuItem>
        ))}
      </TextField>
      <Button variant="contained" onClick={onRefresh} disabled={loading}>
        Refresh
      </Button>
    </Stack>
  )
}

// Spinner, error, empty message or the table - whichever fits the current state.
// runs is the filtered list; totalCount is how many runs were loaded before filtering.
function PipelineContent({ runs, totalCount, loading, error }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  if (runs.length === 0) return <Typography>No pipeline runs match</Typography>
  return (
    <>
      <Typography gutterBottom>
        Showing {runs.length} of {totalCount} runs
      </Typography>
      <PipelineTable runs={runs} />
    </>
  )
}

function PipelineDashboard() {
  const [runs, setRuns] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [searchText, setSearchText] = useState('')
  const [status, setStatus] = useState('ALL')

  // Fetch the runs. Only sets state after the request finishes, so it is safe to call from useEffect.
  function loadRuns() {
    getPipelines()
      .then((data) => setRuns(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }

  // Refresh button: show the spinner and clear any old error, then fetch again.
  function handleRefresh() {
    setLoading(true)
    setError(null)
    loadRuns()
  }

  // Load the runs once, when the section first opens.
  useEffect(() => {
    loadRuns()
  }, [])

  // Worked out on every render from the current state, so it never gets out of date.
  const visibleRuns = filterRuns(runs, searchText, status)

  return (
    <>
      <Typography variant="h4" gutterBottom>
        Pipeline Dashboard
      </Typography>
      <PipelineToolbar
        searchText={searchText}
        onSearchTextChange={setSearchText}
        status={status}
        onStatusChange={setStatus}
        loading={loading}
        onRefresh={handleRefresh}
      />
      <PipelineContent runs={visibleRuns} totalCount={runs.length} loading={loading} error={error} />
    </>
  )
}

export default PipelineDashboard
