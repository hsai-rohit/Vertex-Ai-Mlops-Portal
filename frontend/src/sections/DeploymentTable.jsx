// Display only: shows the deployment rows it is given. Loading stays in ModelDeployment.jsx.
import Paper from '@mui/material/Paper'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import { formatTime } from '../format.js'
import StatusChip from './StatusChip.jsx'

// An empty endpoint has no model, version or machine; show "-" instead of a blank cell.
function orDash(value) {
  return value === null || value === undefined ? '-' : value
}

// "n1-standard-4 + 1 NVIDIA_TESLA_T4", or just the machine type when there is no accelerator.
function machineText(row) {
  if (!row.accelerator_type) return orDash(row.machine_type)
  return `${row.machine_type} + ${row.accelerator_count} ${row.accelerator_type}`
}

// "2 (min 1, max 3)": replicas running now, then the autoscaling range.
function replicaText(row) {
  if (row.status !== 'DEPLOYED') return '0'
  return `${row.replica_count} (min ${row.min_replica_count}, max ${row.max_replica_count})`
}

// The 9 fields of the PRD's deployment dashboard, in the PRD's order.
const DEPLOYMENT_COLUMNS = [
  { label: 'Endpoint Name', render: (row) => row.endpoint_name },
  { label: 'Endpoint ID', render: (row) => row.endpoint_id },
  { label: 'Model Name', render: (row) => orDash(row.model_name) },
  { label: 'Model Version', render: (row) => orDash(row.model_version) },
  { label: 'Deployment Status', render: (row) => <StatusChip status={row.status} /> },
  { label: 'Machine Type', render: machineText },
  { label: 'Replica Count', render: replicaText },
  { label: 'Region', render: (row) => row.region },
  { label: 'Creation Time', render: (row) => formatTime(row.create_time) },
]

function DeploymentTable({ rows }) {
  return (
    // Paper container scrolls sideways; nowrap keeps each cell on one line.
    <TableContainer component={Paper}>
      <Table size="small" sx={{ whiteSpace: 'nowrap' }}>
        <TableHead>
          <TableRow>
            {DEPLOYMENT_COLUMNS.map((column) => (
              <TableCell key={column.label}>{column.label}</TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {rows.map((row) => (
            // One endpoint can hold several models, so the key needs both IDs.
            <TableRow key={`${row.endpoint_id}-${row.deployed_model_id}`}>
              {DEPLOYMENT_COLUMNS.map((column) => (
                <TableCell key={column.label}>{column.render(row)}</TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

export default DeploymentTable
