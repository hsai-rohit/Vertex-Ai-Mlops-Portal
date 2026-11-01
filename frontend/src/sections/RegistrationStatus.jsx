// Display only: progress, error or result of a registration. The upload call is in ModelRegistry.jsx.
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import LinearProgress from '@mui/material/LinearProgress'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { formatLabels, formatTime } from '../format.js'

// "pickle, 58 bytes, modules: sklearn"
function fileCheckText(check) {
  return `${check.file_type}, ${check.size_bytes} bytes, modules: ${check.modules.join(', ')}`
}

// The stored metadata, one row per field: [label, function that reads the value].
const METADATA_ROWS = [
  ['Model Name', (m) => m.model_name],
  ['Display Name', (m) => m.display_name],
  ['Description', (m) => m.description],
  ['Framework', (m) => m.framework],
  ['Framework Version', (m) => m.framework_version],
  ['Python Version', (m) => m.python_version],
  ['Artifact Location', (m) => m.artifact_location],
  ['Labels', (m) => formatLabels(m.labels)],
  ['Tags', (m) => (m.tags.length > 0 ? m.tags.join(', ') : '-')],
  ['Owner', (m) => m.owner],
  ['Version', (m) => m.version],
  ['Environment', (m) => m.environment],
  ['Serving Container', (m) => m.serving_image],
  ['Original File', (m) => m.original_filename],
  ['File Check', (m) => fileCheckText(m.file_check)],
  ['Vertex Model', (m) => m.vertex_model],
  ['Registered At', (m) => formatTime(m.registered_at)],
]

// The five registration steps, each with a status chip.
function StepList({ steps }) {
  return (
    <Stack spacing={1} sx={{ my: 2 }}>
      {steps.map((step) => (
        <Box
          key={step.name}
          sx={{ display: 'flex', alignItems: 'center', gap: 1 }}
        >
          <Chip
            label={step.status}
            color={step.status === 'DONE' ? 'success' : 'default'}
            size="small"
          />
          <Typography>{step.name}</Typography>
        </Box>
      ))}
    </Stack>
  )
}

function MetadataTable({ metadata }) {
  return (
    <TableContainer component={Paper}>
      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell>Field</TableCell>
            <TableCell>Value</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {METADATA_ROWS.map(([label, value]) => (
            <TableRow key={label}>
              <TableCell sx={{ whiteSpace: 'nowrap' }}>{label}</TableCell>
              {/* Empty values (e.g. no description) show "-". */}
              <TableCell sx={{ wordBreak: 'break-word' }}>{value(metadata) || '-'}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

function RegistrationStatus({ submitting, result, error }) {
  if (submitting) {
    return (
      <Box sx={{ mb: 3 }}>
        <LinearProgress sx={{ mb: 1 }} />
        <Typography>Registering... uploading to Cloud Storage and Vertex AI Model Registry (about a minute)</Typography>
      </Box>
    )
  }
  // The backend's message names the step that failed.
  if (error) return <Alert severity="error" sx={{ mb: 3 }}>{error}</Alert>
  if (!result) return null
  const metadata = result.metadata
  return (
    <Box sx={{ mb: 3 }}>
      <Alert severity="success">
        Registered {metadata.model_name} version {metadata.version} (Vertex version {metadata.vertex_version_id})
      </Alert>
      <StepList steps={result.steps} />
      {!metadata.file_check.scan_complete && (
        <Alert severity="info" sx={{ mb: 2 }}>
          Joblib file: the scan stopped at the embedded numpy data, so only the classes before it were checked.
        </Alert>
      )}
      <MetadataTable metadata={metadata} />
    </Box>
  )
}

export default RegistrationStatus
