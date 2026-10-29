// Details dialog for ONE pipeline run. Unlike the display-only child files,
// it loads its own run's details, so the dashboard only has to remember which run is open.
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import { getPipelineDetails } from '../api.js'

// Spinner, error or the run's details - whichever fits the current state.
function DetailsContent({ details, loading, error }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  return (
    <>
      {/* No button when the backend could not build a logs link. */}
      {details.logging_url && (
        <Button
          variant="outlined"
          href={details.logging_url}
          target="_blank"
          rel="noopener noreferrer"
        >
          Open run logs in Cloud Logging
        </Button>
      )}
      {/* Parameters and tasks tables come in step 3 */}
    </>
  )
}

function PipelineDetails({ jobId, onClose }) {
  const [details, setDetails] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // Load this run's details. Only sets state after the request finishes
  // (same pattern as loadRuns in the dashboard), so it is safe inside useEffect.
  useEffect(() => {
    getPipelineDetails(jobId)
      .then((data) => setDetails(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [jobId])

  return (
    // Always open: the dashboard only renders this dialog when a run is selected.
    <Dialog open onClose={onClose} fullWidth maxWidth="md">
      <DialogTitle>{jobId}</DialogTitle>
      <DialogContent dividers>
        <DetailsContent details={details} loading={loading} error={error} />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Close</Button>
      </DialogActions>
    </Dialog>
  )
}

export default PipelineDetails
