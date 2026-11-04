// Details dialog for ONE pipeline run. Unlike the display-only child files,
// it loads its own run's details, so the dashboard only has to remember which run is open.
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Link from '@mui/material/Link'
import Paper from '@mui/material/Paper'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { getPipelineDetails } from '../api.js'
import { formatDuration, formatTime } from '../format.js'
import PipelineGraph from './PipelineGraph.jsx'
import StatusChip from './StatusChip.jsx'

function ParametersTable({ parameters }) {
  const entries = Object.entries(parameters)
  if (entries.length === 0) return <Typography>No parameters</Typography>
  return (
    <TableContainer component={Paper}>
      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell>Name</TableCell>
            <TableCell>Value</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {entries.map(([name, value]) => (
            <TableRow key={name}>
              <TableCell>{name}</TableCell>
              {/* String() because React shows nothing for true/false. */}
              <TableCell>{String(value)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

// A step that never ran (NOT_TRIGGERED) has no times, machine type or logs link,
// so those cells show "-".
function renderTaskLogs(task) {
  if (!task.logging_url) return '-'
  return (
    <Link href={task.logging_url} target="_blank" rel="noopener noreferrer">
      View logs
    </Link>
  )
}

// One entry per table column. Header and cells are both built from this list.
const TASK_COLUMNS = [
  { label: 'Task', render: (task) => task.task_name },
  { label: 'Status', render: (task) => <StatusChip status={task.status} /> },
  { label: 'Machine Type', render: (task) => task.machine_type || '-' },
  { label: 'Start Time', render: (task) => formatTime(task.start_time) },
  { label: 'End Time', render: (task) => formatTime(task.end_time) },
  { label: 'Runtime', render: (task) => formatDuration(task.duration_seconds) },
  { label: 'Logs', render: renderTaskLogs },
]

function TasksTable({ tasks }) {
  return (
    <TableContainer component={Paper}>
      <Table size="small" sx={{ whiteSpace: 'nowrap' }}>
        <TableHead>
          <TableRow>
            {TASK_COLUMNS.map((column) => (
              <TableCell key={column.label}>{column.label}</TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {tasks.map((task) => (
            <TableRow key={task.task_name}>
              {TASK_COLUMNS.map((column) => (
                <TableCell key={column.label}>{column.render(task)}</TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

// Spinner, error or the run's details - whichever fits the current state.
function DetailsContent({ details, loading, error }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  return (
    <>
      {/* No button when the backend could not build a logs link. */}
      {details.logging_url && (
        <Button
          variant="outlined"
          href={details.logging_url}
          target="_blank"
          rel="noopener noreferrer"
        >
          Open run logs in Cloud Logging
        </Button>
      )}
      <Typography variant="h6" sx={{ mt: 3 }}>
        Parameters
      </Typography>
      <ParametersTable parameters={details.parameters} />
      <Typography variant="h6" sx={{ mt: 3 }}>
        Execution graph
      </Typography>
      <PipelineGraph tasks={details.tasks} />
      <Typography variant="h6" sx={{ mt: 3 }}>
        Tasks
      </Typography>
      <TasksTable tasks={details.tasks} />
    </>
  )
}

function PipelineDetails({ jobId, onClose }) {
  const [details, setDetails] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // Load this run's details. Only sets state after the request finishes
  // (same pattern as loadRuns in the dashboard), so it is safe inside useEffect.
  useEffect(() => {
    getPipelineDetails(jobId)
      .then((data) => setDetails(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [jobId])

  return (
    // Always open: the dashboard only renders this dialog when a run is selected.
    <Dialog open onClose={onClose} fullWidth maxWidth="md">
      <DialogTitle>{jobId}</DialogTitle>
      <DialogContent dividers>
        <DetailsContent details={details} loading={loading} error={error} />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Close</Button>
      </DialogActions>
    </Dialog>
  )
}

export default PipelineDetails
