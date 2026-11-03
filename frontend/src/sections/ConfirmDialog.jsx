// Confirmation for undeploying a model or deleting an endpoint. Display only, apart from
// the text the user types; EndpointManagement.jsx makes the API call.
import { useState } from 'react'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableRow from '@mui/material/TableRow'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { formatSplit } from '../format.js'

// The PRD's safety fields: what will be affected, shown before anything is changed.
function safetyFields(endpoint, model) {
  let predictions = 'Not available'
  if (model && model.active_predictions !== null) {
    predictions = `${model.active_predictions} in the last ${endpoint.prediction_window_minutes} minutes`
  }
  return [
    ['Endpoint Name', endpoint.endpoint_name],
    ['Endpoint ID', endpoint.endpoint_id],
    ['Model Name', model ? `${model.model_name} v${model.model_version}` : 'none'],
    ['Traffic Percentage', model ? `${model.traffic_percentage}%` : '-'],
    ['Active Predictions', model ? predictions : '-'],
  ]
}

function ConfirmDialog({ action, endpoint, model, busy, error, onCancel, onConfirm }) {
  const [typed, setTyped] = useState('')
  const isUndeploy = action === 'undeploy'
  const buttonText = isUndeploy ? 'Undeploy' : 'Delete endpoint'
  // Exact match, case-sensitive: the backend checks the same rule again.
  const nameMatches = typed === endpoint.endpoint_name

  return (
    <Dialog open onClose={busy ? undefined : onCancel} fullWidth maxWidth="sm">
      <DialogTitle>{isUndeploy ? 'Undeploy model' : 'Delete endpoint'}</DialogTitle>
      <DialogContent dividers>
        <Table size="small" sx={{ mb: 2 }}>
          <TableBody>
            {safetyFields(endpoint, model).map(([label, value]) => (
              <TableRow key={label}>
                <TableCell sx={{ fontWeight: 'bold' }}>{label}</TableCell>
                <TableCell>{value}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {isUndeploy && (
          <>
            <Typography gutterBottom>
              Traffic after undeploy: {formatSplit(model.split_after_undeploy, 'none (this is the last model)')}
            </Typography>
            <Alert severity="warning" sx={{ mb: 2 }}>
              This stops the model's machines. Requests sent to this model will fail; it stops costing money.
            </Alert>
          </>
        )}
        {!isUndeploy && (
          <Alert severity="warning" sx={{ mb: 2 }}>
            This permanently deletes the endpoint. It has no deployed models.
          </Alert>
        )}
        <TextField
          label={`Type ${endpoint.endpoint_name} to confirm`}
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
          fullWidth
          autoFocus
          disabled={busy}
        />
        {error && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {error}
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onCancel} disabled={busy}>
          Cancel
        </Button>
        <Button variant="contained" color="error" onClick={() => onConfirm(typed)} disabled={!nameMatches || busy}>
          {buttonText}
        </Button>
      </DialogActions>
    </Dialog>
  )
}

export default ConfirmDialog
