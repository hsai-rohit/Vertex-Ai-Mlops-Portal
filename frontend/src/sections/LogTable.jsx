// Display only: shows the log entries it is given. Loading and logic stay in LogViewer.jsx.
import Chip from '@mui/material/Chip'
import Paper from '@mui/material/Paper'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import { formatTime } from '../format.js'

// MUI colour for each Cloud Logging severity; DEFAULT and anything not listed stay grey.
const SEVERITY_COLORS = {
  DEBUG: 'default',
  INFO: 'info',
  NOTICE: 'info',
  WARNING: 'warning',
  ERROR: 'error',
  CRITICAL: 'error',
  ALERT: 'error',
  EMERGENCY: 'error',
}

function SeverityChip({ severity }) {
  return <Chip label={severity} color={SEVERITY_COLORS[severity] || 'default'} size="small" />
}

const LOG_COLUMNS = [
  { label: 'Time', render: (entry) => formatTime(entry.timestamp) },
  { label: 'Severity', render: (entry) => <SeverityChip severity={entry.severity} /> },
  { label: 'Task', render: (entry) => entry.task_name },
  { label: 'Message', render: (entry) => entry.message || '(empty message)' },
]

// Time, Severity and Task stay on one line; Message wraps.
// pre-wrap keeps the indentation of printed JSON and traceback lines, and wraps long lines.
function cellStyle(label) {
  if (label === 'Message') return { whiteSpace: 'pre-wrap', wordBreak: 'break-word' }
  return { whiteSpace: 'nowrap' }
}

function LogTable({ entries, onEntryClick }) {
  return (
    // A run has a few hundred lines, so the table scrolls inside the page
    // with its header kept visible.
    <TableContainer component={Paper} sx={{ maxHeight: 600 }}>
      <Table size="small" stickyHeader>
        <TableHead>
          <TableRow>
            {LOG_COLUMNS.map((column) => (
              <TableCell key={column.label}>{column.label}</TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {entries.map((entry) => (
            // Vertex reuses one insertId for all of a task's run-level events,
            // so the timestamp is added to make the key unique.
            // hover + pointer cursor: same as the pipeline table, shows the row can be clicked.
            <TableRow
              key={`${entry.insert_id}-${entry.timestamp}`}
              hover
              onClick={() => onEntryClick(entry)}
              sx={{ cursor: 'pointer' }}
            >
              {LOG_COLUMNS.map((column) => (
                <TableCell key={column.label} sx={cellStyle(column.label)}>
                  {column.render(entry)}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

export default LogTable
