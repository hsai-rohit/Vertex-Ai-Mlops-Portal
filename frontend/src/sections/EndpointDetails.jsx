// Details dialog for ONE endpoint. Unlike the display-only child files,
// it loads its own endpoint, so the section only has to remember which endpoint is open.
// The Undeploy and Delete buttons only report back; EndpointManagement.jsx calls the APIs.
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Typography from '@mui/material/Typography'
import { getEndpointDetails } from '../api.js'
import { formatCost, formatSplit, formatTime } from '../format.js'
import EndpointModelsTable from './EndpointModelsTable.jsx'

// One "Label: value" line of the endpoint summary.
function InfoLine({ label, value }) {
  return (
    <Typography>
      <strong>{label}:</strong> {value}
    </Typography>
  )
}

function ModelsPart({ details, onUndeploy, actionsDisabled }) {
  if (details.deployed_models.length === 0) {
    return <Typography>No models deployed. This endpoint can be deleted.</Typography>
  }
  return (
    <>
      <EndpointModelsTable
        models={details.deployed_models}
        onUndeploy={(model) => onUndeploy(details, model)}
        actionsDisabled={actionsDisabled}
      />
      <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
        Active predictions = predictions in the last {details.prediction_window_minutes} minutes (Cloud Monitoring;
        can be a few minutes behind).
      </Typography>
      {!details.predictions_available && (
        <Typography variant="body2" color="text.secondary">
          Cloud Monitoring could not be read, so active predictions are not available.
        </Typography>
      )}
    </>
  )
}

// Spinner, error or the endpoint's details - whichever fits the current state.
function DetailsContent({ details, currency, loading, error, onUndeploy, actionsDisabled }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  const cost = details.cost
  return (
    <>
      <InfoLine label="Region" value={details.region} />
      <InfoLine label="Created" value={formatTime(details.create_time)} />
      <InfoLine label="Request-response logging" value={details.request_response_logging ? 'On' : 'Off'} />
      <InfoLine
        label="Estimated cost"
        value={`${formatCost(cost.hourly_cost, currency)} / hour, ${formatCost(cost.daily_cost, currency)} / day, ${formatCost(cost.monthly_cost, currency)} / month`}
      />
      <InfoLine label="Traffic split" value={formatSplit(details.traffic_split, '-')} />
      <Typography variant="h6" sx={{ mt: 3 }}>
        Deployed models
      </Typography>
      <ModelsPart details={details} onUndeploy={onUndeploy} actionsDisabled={actionsDisabled} />
    </>
  )
}

function EndpointDetails({ endpointId, currency, onClose, onUndeploy, onDelete, actionsDisabled }) {
  const [details, setDetails] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // Load this endpoint once. Only sets state after the request finishes, so it is safe inside useEffect.
  useEffect(() => {
    getEndpointDetails(endpointId)
      .then((data) => setDetails(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [endpointId])

  // The name is only known once loaded; until then the title shows just the ID.
  const title = details ? `${details.endpoint_name} (${endpointId})` : endpointId

  return (
    // Always open: the section only renders this dialog when an endpoint is selected.
    <Dialog open onClose={onClose} fullWidth maxWidth="lg">
      <DialogTitle>{title}</DialogTitle>
      <DialogContent dividers>
        <DetailsContent
          details={details}
          currency={currency}
          loading={loading}
          error={error}
          onUndeploy={onUndeploy}
          actionsDisabled={actionsDisabled}
        />
      </DialogContent>
      <DialogActions>
        {/* Vertex refuses to delete an endpoint that still has models, so the button waits for that. */}
        {details && !details.can_delete && (
          <Typography variant="body2" color="text.secondary">
            Undeploy all models first
          </Typography>
        )}
        {details && (
          <Button color="error" onClick={() => onDelete(details)} disabled={!details.can_delete || actionsDisabled}>
            Delete endpoint
          </Button>
        )}
        <Button onClick={onClose}>Close</Button>
      </DialogActions>
    </Dialog>
  )
}

export default EndpointDetails
