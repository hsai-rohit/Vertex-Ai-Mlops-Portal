import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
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
import { formatDuration, formatLabels, formatTime } from '../format.js'
import PipelineDetails from './PipelineDetails.jsx'
import PipelineToolbar from './PipelineToolbar.jsx'
import StatusChip from './StatusChip.jsx'

// Keep runs whose name contains the search text (any case), whose status matches,
// and whose creation time is between fromDate and toDate (both days included).
// 'ALL' means no status filter; an empty date means no limit on that side.
function filterRuns(runs, searchText, status, fromDate, toDate) {
  const search = searchText.trim().toLowerCase()
  // Adding the time makes JavaScript read the date in local time;
  // a bare "2026-10-27" would be read as UTC.
  const fromLimit = new Date(fromDate + 'T00:00:00')
  const toLimit = new Date(toDate + 'T23:59:59.999')
  return runs.filter((run) => {
    const name = (run.pipeline_name || '').toLowerCase()
    const nameMatches = name.includes(search)
    const statusMatches = status === 'ALL' || run.status === status
    const created = new Date(run.create_time)
    const fromMatches = fromDate === '' || created >= fromLimit
    const toMatches = toDate === '' || created <= toLimit
    return nameMatches && statusMatches && fromMatches && toMatches
  })
}

// Sort by creation time, because a pending or queued run has no start time yet.
// We copy first because .sort() changes the list in place,
// and React state must never be changed directly.
function sortRuns(runs, newestFirst) {
  return [...runs].sort((a, b) => {
    const oldestFirstOrder = new Date(a.create_time) - new Date(b.create_time)
    return newestFirst ? -oldestFirstOrder : oldestFirstOrder
  })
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

function PipelineTable({ runs, onRunClick }) {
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
            // hover + pointer cursor show users that a row can be clicked.
            <TableRow
              key={run.job_id}
              hover
              onClick={() => onRunClick(run.job_id)}
              sx={{ cursor: 'pointer' }}
            >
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
// runs is the filtered list; totalCount is how many runs were loaded before filtering.
function PipelineContent({ runs, totalCount, loading, error, onRunClick }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  if (runs.length === 0) return <Typography>No pipeline runs match</Typography>
  return (
    <>
      <Typography gutterBottom>
        Showing {runs.length} of {totalCount} runs
      </Typography>
      <PipelineTable runs={runs} onRunClick={onRunClick} />
    </>
  )
}

function PipelineDashboard() {
  const [runs, setRuns] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [searchText, setSearchText] = useState('')
  const [status, setStatus] = useState('ALL')
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')
  const [newestFirst, setNewestFirst] = useState(true)
  // job_id of the run whose details dialog is open (null = no dialog open).
  const [selectedJobId, setSelectedJobId] = useState(null)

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
  const visibleRuns = sortRuns(filterRuns(runs, searchText, status, fromDate, toDate), newestFirst)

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
        fromDate={fromDate}
        onFromDateChange={setFromDate}
        toDate={toDate}
        onToDateChange={setToDate}
        newestFirst={newestFirst}
        onNewestFirstChange={setNewestFirst}
        loading={loading}
        onRefresh={handleRefresh}
      />
      <PipelineContent
        runs={visibleRuns}
        totalCount={runs.length}
        loading={loading}
        error={error}
        onRunClick={setSelectedJobId}
      />
      {/* key = a fresh dialog (fresh state) for every run, so it never shows the previous run's data. */}
      {selectedJobId && (
        <PipelineDetails
          key={selectedJobId}
          jobId={selectedJobId}
          onClose={() => setSelectedJobId(null)}
        />
      )}
    </>
  )
}

export default PipelineDashboard
