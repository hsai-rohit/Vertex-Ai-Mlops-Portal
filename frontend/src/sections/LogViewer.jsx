import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import { getPipelines, getRunLogs } from '../api.js'
import LogPayloadDialog from './LogPayloadDialog.jsx'
import LogTable from './LogTable.jsx'
import LogToolbar from './LogToolbar.jsx'
import RunPicker from './RunPicker.jsx'

// Cloud Logging's levels, lowest first.
const SEVERITY_ORDER = ['DEFAULT', 'DEBUG', 'INFO', 'NOTICE', 'WARNING', 'ERROR', 'CRITICAL', 'ALERT', 'EMERGENCY']

// Position of a level in SEVERITY_ORDER, so levels can be compared; 0 if not listed.
function severityRank(severity) {
  const index = SEVERITY_ORDER.indexOf(severity)
  return index === -1 ? 0 : index
}

// Keep entries of the chosen task, at or above the minimum severity, whose message
// contains the search text (any case). 'ALL' means no filter.
// The backend sends the run's entries once, so filters cost no extra Cloud Logging calls.
function filterEntries(entries, task, minSeverity, searchText) {
  const search = searchText.trim().toLowerCase()
  return entries.filter((entry) => {
    const taskMatches = task === 'ALL' || entry.task_name === task
    // A minimum level, like Logs Explorer: "Warning" shows WARNING and everything worse.
    const severityMatches =
      minSeverity === 'ALL' || severityRank(entry.severity) >= severityRank(minSeverity)
    const messageMatches = entry.message.toLowerCase().includes(search)
    return taskMatches && severityMatches && messageMatches
  })
}

// Each task name once, sorted, for the Task filter.
function uniqueTaskNames(entries) {
  return [...new Set(entries.map((entry) => entry.task_name))].sort()
}

// Spinner, error, empty message or the logs - whichever fits the current state.
// toolbar is the filter controls, built by LogViewer; entries is the filtered list.
function LogContent({ runs, loading, error, logs, entries, toolbar, onEntryClick }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  if (runs.length === 0) return <Typography>No pipeline runs yet</Typography>
  if (!logs) return null
  const total = logs.entries.length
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
      {total >= logs.max_entries && (
        <Alert severity="info" sx={{ mb: 2 }}>
          Only the newest {logs.max_entries} entries are loaded. Open Cloud Logging to see older ones.
        </Alert>
      )}
      {toolbar}
      <Typography gutterBottom>
        Showing {entries.length} of {total} entries
      </Typography>
      {total === 0 && <Typography>No log entries for this run yet</Typography>}
      {total > 0 && entries.length === 0 && <Typography>No log entries match</Typography>}
      {entries.length > 0 && <LogTable entries={entries} onEntryClick={onEntryClick} />}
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
  const [task, setTask] = useState('ALL')
  const [minSeverity, setMinSeverity] = useState('ALL')
  const [searchText, setSearchText] = useState('')
  // The log entry whose JSON dialog is open (null = no dialog open).
  const [selectedEntry, setSelectedEntry] = useState(null)

  // Called from the run picker (and once after the runs load), never directly in useEffect.
  // Clears the old logs first, so the screen never shows one run's name with another's logs.
  function loadLogs(jobId) {
    setSelectedJobId(jobId)
    setLogs(null)
    setError(null)
    // Each run has its own task names, so an old choice may not exist in the new run.
    setTask('ALL')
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

  // Worked out on every render from the current state, so it never gets out of date.
  const allEntries = logs ? logs.entries : []
  const visibleEntries = filterEntries(allEntries, task, minSeverity, searchText)
  const taskNames = uniqueTaskNames(allEntries)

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
        entries={visibleEntries}
        toolbar={
          <LogToolbar
            task={task}
            onTaskChange={setTask}
            taskNames={taskNames}
            minSeverity={minSeverity}
            onMinSeverityChange={setMinSeverity}
            searchText={searchText}
            onSearchTextChange={setSearchText}
          />
        }
        onEntryClick={setSelectedEntry}
      />
      {selectedEntry && (
        <LogPayloadDialog entry={selectedEntry} onClose={() => setSelectedEntry(null)} />
      )}
    </>
  )
}

export default LogViewer
