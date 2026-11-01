// Details dialog for ONE log entry. Display only: unlike PipelineDetails it loads
// nothing, the section passes the entry in.
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Typography from '@mui/material/Typography'
import { formatTime } from '../format.js'

// Keeps the JSON indentation and wraps long lines.
const PRE_STYLE = {
  m: 0,
  p: 2,
  bgcolor: 'grey.100',
  borderRadius: 1,
  fontSize: 13,
  whiteSpace: 'pre-wrap',
  wordBreak: 'break-word',
}

function LogPayloadDialog({ entry, onClose }) {
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="md">
      <DialogTitle>{`${entry.severity} · ${entry.task_name}`}</DialogTitle>
      <DialogContent dividers>
        <Typography variant="body2" color="text.secondary" gutterBottom>
          {formatTime(entry.timestamp)}
        </Typography>
        {entry.payload && (
          <>
            <Typography variant="h6">Structured JSON payload</Typography>
            <Box component="pre" sx={PRE_STYLE}>
              {JSON.stringify(entry.payload, null, 2)}
            </Box>
          </>
        )}
        {/* Inside the JSON the trace's line breaks show as \n, so it is shown again
            as plain text that reads like a normal Python traceback. */}
        {entry.payload?.stack_trace && (
          <>
            <Typography variant="h6" sx={{ mt: 2 }}>
              Stack trace
            </Typography>
            <Box component="pre" sx={PRE_STYLE}>
              {entry.payload.stack_trace}
            </Box>
          </>
        )}
        {!entry.payload && (
          <>
            <Typography>Plain text entry (no JSON payload)</Typography>
            <Box component="pre" sx={PRE_STYLE}>
              {entry.message}
            </Box>
          </>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Close</Button>
      </DialogActions>
    </Dialog>
  )
}

export default LogPayloadDialog
