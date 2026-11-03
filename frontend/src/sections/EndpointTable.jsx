// Display only: shows the endpoints it is given. Loading stays in EndpointManagement.jsx.
import Button from '@mui/material/Button'
import Paper from '@mui/material/Paper'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import { formatCost } from '../format.js'
import StatusChip from './StatusChip.jsx'

// "iris-classifier v1 (100%), ..." or "-" for an endpoint with no model.
function modelsText(endpoint) {
  if (endpoint.models.length === 0) return '-'
  return endpoint.models
    .map((model) => `${model.model_name} v${model.model_version} (${model.traffic_percentage}%)`)
    .join(', ')
}

const ENDPOINT_COLUMNS = [
  { label: 'Endpoint Name', render: (endpoint) => endpoint.endpoint_name },
  { label: 'Endpoint ID', render: (endpoint) => endpoint.endpoint_id },
  { label: 'Region', render: (endpoint) => endpoint.region },
  { label: 'Models', render: modelsText },
  { label: 'Status', render: (endpoint) => <StatusChip status={endpoint.status} /> },
  { label: 'Estimated Hourly Cost', render: (endpoint, currency) => formatCost(endpoint.hourly_cost, currency) },
]

function EndpointTable({ endpoints, currency, onDetails }) {
  return (
    // Paper container scrolls sideways; nowrap keeps each cell on one line.
    <TableContainer component={Paper}>
      <Table size="small" sx={{ whiteSpace: 'nowrap' }}>
        <TableHead>
          <TableRow>
            {ENDPOINT_COLUMNS.map((column) => (
              <TableCell key={column.label}>{column.label}</TableCell>
            ))}
            <TableCell />
          </TableRow>
        </TableHead>
        <TableBody>
          {endpoints.map((endpoint) => (
            <TableRow key={endpoint.endpoint_id}>
              {ENDPOINT_COLUMNS.map((column) => (
                <TableCell key={column.label}>{column.render(endpoint, currency)}</TableCell>
              ))}
              <TableCell>
                <Button size="small" onClick={() => onDetails(endpoint.endpoint_id)}>
                  Details
                </Button>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

export default EndpointTable
