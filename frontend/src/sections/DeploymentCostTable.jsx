// Display only: shows the cost per endpoint it is given. Loading stays in ModelDeployment.jsx.
import Paper from '@mui/material/Paper'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { formatCost, formatDuration } from '../format.js'

// formatDuration expects whole seconds; an empty endpoint has no running time.
function runningText(seconds) {
  if (seconds === null || seconds === undefined) return '-'
  return formatDuration(Math.round(seconds))
}

// Each column is a function of (endpoint, currency), so the money columns can format in the right currency.
const COST_COLUMNS = [
  { label: 'Endpoint Name', render: (endpoint) => endpoint.endpoint_name },
  { label: 'Current Machine Type', render: (endpoint) => endpoint.machine_types },
  { label: 'Replica Count', render: (endpoint) => endpoint.replica_count },
  { label: 'Estimated Hourly Cost', render: (endpoint, currency) => formatCost(endpoint.hourly_cost, currency) },
  { label: 'Estimated Daily Cost', render: (endpoint, currency) => formatCost(endpoint.daily_cost, currency) },
  { label: 'Estimated Monthly Cost', render: (endpoint, currency) => formatCost(endpoint.monthly_cost, currency) },
  {
    label: 'Accelerator Cost (per hour)',
    render: (endpoint, currency) => formatCost(endpoint.accelerator_cost_per_hour, currency),
  },
  { label: 'Running For', render: (endpoint) => runningText(endpoint.running_seconds) },
  { label: 'Cost So Far', render: (endpoint, currency) => formatCost(endpoint.cost_so_far, currency) },
]

function DeploymentCostTable({ endpointCosts, region, currency }) {
  return (
    <>
      {/* Paper container scrolls sideways; nowrap keeps each cell on one line. */}
      <TableContainer component={Paper}>
        <Table size="small" sx={{ whiteSpace: 'nowrap' }}>
          <TableHead>
            <TableRow>
              {COST_COLUMNS.map((column) => (
                <TableCell key={column.label}>{column.label}</TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody>
            {endpointCosts.map((endpoint) => (
              <TableRow key={endpoint.endpoint_id}>
                {COST_COLUMNS.map((column) => (
                  <TableCell key={column.label}>{column.render(endpoint, currency)}</TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
      <Typography variant="caption" color="text.secondary" component="p" sx={{ mt: 1 }}>
        Estimated from Vertex AI online prediction list prices in config.yaml (prediction_pricing, {region},{' '}
        {currency}): hourly = (machine + accelerators) × replicas, daily = hourly × 24, monthly = hourly × 730.
        Vertex AI bills every replica in 30-second steps while a model is deployed, even with no traffic, so
        undeploy endpoints when you are done. Cost so far assumes the current replica count since the model was
        deployed.
      </Typography>
    </>
  )
}

export default DeploymentCostTable
