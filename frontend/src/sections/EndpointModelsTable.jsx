// Display only: the deployed models of one endpoint, shown in EndpointDetails.jsx.
import Button from '@mui/material/Button'
import Paper from '@mui/material/Paper'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import { formatTime, machineText, orDash } from '../format.js'

// null means Cloud Monitoring could not be read; 0 means it was read and there were none.
function predictionsText(model) {
  return model.active_predictions === null ? 'Not available' : model.active_predictions
}

const MODEL_COLUMNS = [
  { label: 'Model', render: (model) => model.model_name },
  { label: 'Version', render: (model) => model.model_version },
  { label: 'Deployed Model ID', render: (model) => model.deployed_model_id },
  { label: 'Traffic %', render: (model) => model.traffic_percentage },
  { label: 'Machine Type', render: machineText },
  {
    label: 'Replicas',
    render: (model) => `${model.replica_count} (min ${model.min_replica_count}, max ${model.max_replica_count})`,
  },
  { label: 'Service Account', render: (model) => orDash(model.service_account) },
  { label: 'Deployed At', render: (model) => formatTime(model.create_time) },
  { label: 'Active Predictions', render: predictionsText },
]

function EndpointModelsTable({ models, onUndeploy, actionsDisabled }) {
  return (
    <TableContainer component={Paper}>
      <Table size="small" sx={{ whiteSpace: 'nowrap' }}>
        <TableHead>
          <TableRow>
            {MODEL_COLUMNS.map((column) => (
              <TableCell key={column.label}>{column.label}</TableCell>
            ))}
            <TableCell>Action</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {models.map((model) => (
            <TableRow key={model.deployed_model_id}>
              {MODEL_COLUMNS.map((column) => (
                <TableCell key={column.label}>{column.render(model)}</TableCell>
              ))}
              <TableCell>
                <Button
                  size="small"
                  variant="outlined"
                  color="error"
                  onClick={() => onUndeploy(model)}
                  disabled={actionsDisabled}
                >
                  Undeploy
                </Button>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

export default EndpointModelsTable
