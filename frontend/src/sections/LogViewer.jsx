import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import { getPipelines, getRunLogs } from '../api.js'
import LogTable from './LogTable.jsx'
import RunPicker from './RunPicker.jsx'

// Spinner, error, empty message or the logs - whichever fits the current state.
function LogContent({ runs, loading, error, logs }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  if (runs.length === 0) return <Typography>No pipeline runs yet</Typography>
  if (!logs) return null
  return (
    <>
      {/* No button when the backend could not build a logs link. */}
      {logs.logging_url && (
        <Button
          variant="outlined"
          href={logs.logging_url}
          target="_blank"
          rel="noopener noreferrer"
          sx={{ mb: 2 }}
        >
          Open in Cloud Logging
        </Button>
      )}
      {logs.entries.length >= logs.max_entries && (
        <Alert severity="info" sx={{ mb: 2 }}>
          Only the newest {logs.max_entries} entries are loaded. Open Cloud Logging to see older ones.
        </Alert>
      )}
      <Typography gutterBottom>Showing {logs.entries.length} entries</Typography>
      {logs.entries.length === 0 ? (
        <Typography>No log entries for this run yet</Typography>
      ) : (
        <LogTable entries={logs.entries} />
      )}
    </>
  )
}

function LogViewer() {
  const [runs, setRuns] = useState([])
  const [runsLoading, setRunsLoading] = useState(true)
  const [selectedJobId, setSelectedJobId] = useState('')
  const [logs, setLogs] = useState(null)
  const [logsLoading, setLogsLoading] = useState(false)
  const [error, setError] = useState(null)

  // Called from the run picker (and once after the runs load), never directly in useEffect.
  // Clears the old logs first, so the screen never shows one run's name with another's logs.
  function loadLogs(jobId) {
    setSelectedJobId(jobId)
    setLogs(null)
    setError(null)
    setLogsLoading(true)
    getRunLogs(jobId)
      .then((data) => setLogs(data))
      .catch((err) => setError(err.message))
      .finally(() => setLogsLoading(false))
  }

  // Load the runs once. State is only set after the request finishes
  // (same pattern as the other sections), so it is safe inside useEffect.
  useEffect(() => {
    getPipelines()
      .then((data) => {
        setRuns(data)
        // The list is newest first, so show the newest run's logs straight away.
        if (data.length > 0) loadLogs(data[0].job_id)
      })
      .catch((err) => setError(err.message))
      .finally(() => setRunsLoading(false))
  }, [])

  return (
    <>
      <Typography variant="h4" gutterBottom>
        Log Viewer
      </Typography>
      {runs.length > 0 && (
        <RunPicker
          runs={runs}
          selectedJobId={selectedJobId}
          onChange={loadLogs}
          disabled={logsLoading}
        />
      )}
      <LogContent
        runs={runs}
        loading={runsLoading || logsLoading}
        error={error}
        logs={logs}
      />
    </>
  )
}

export default LogViewer
