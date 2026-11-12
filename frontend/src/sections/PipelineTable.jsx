// Display-only: one page of pipeline runs plus the pagination bar under it.
// No fetching or state; PipelineDashboard loads the page and passes it in.
import Paper from '@mui/material/Paper'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TablePagination from '@mui/material/TablePagination'
import TableRow from '@mui/material/TableRow'
import { formatDuration, formatLabels, formatTime } from '../format.js'
import StatusChip from './StatusChip.jsx'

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

function PipelineTable({ runs, total, page, pageSize, onPageChange, onPageSizeChange, onRunClick }) {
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
            <TableRow key={run.job_id} hover onClick={() => onRunClick(run.job_id)} sx={{ cursor: 'pointer' }}>
              {COLUMNS.map((column) => (
                <TableCell key={column.label}>{column.render(run)}</TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
      {/* MUI counts pages from 0, like the backend's page parameter. Shows "11–20 of 35". */}
      <TablePagination
        component="div"
        count={total}
        page={page}
        onPageChange={(event, newPage) => onPageChange(newPage)}
        rowsPerPage={pageSize}
        onRowsPerPageChange={(event) => onPageSizeChange(Number(event.target.value))}
        rowsPerPageOptions={[5, 10, 25, 50]}
      />
    </TableContainer>
  )
}

export default PipelineTable
