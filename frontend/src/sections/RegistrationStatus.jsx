// Display only: progress, error or result of a registration. The upload call is in ModelRegistry.jsx.
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import LinearProgress from '@mui/material/LinearProgress'
import Link from '@mui/material/Link'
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

// "pickle, 58 bytes, modules: sklearn", or "other, 48463 bytes" for a Method 2 artifact that isn't a pickle.
function fileCheckText(check) {
  const text = `${check.file_type}, ${check.size_bytes} bytes`
  return check.modules ? `${text}, modules: ${check.modules.join(', ')}` : text
}

// "predictor.py, 736 bytes, functions: load, predict, imports: lightgbm, numpy, os"
function predictorCheckText(check) {
  const functions = check.functions.join(', ')
  const imports = check.imports.join(', ')
  return `predictor.py, ${check.size_bytes} bytes, functions: ${functions}, imports: ${imports}`
}

// Link to the Cloud Build log, labelled with the build ID.
function buildLink(build) {
  return (
    <Link
      href={build.log_url}
      target="_blank"
      rel="noreferrer"
    >
      {build.id}
    </Link>
  )
}

// The stored metadata, one row per field: [label, function that reads the value].
// A value of undefined or null means "not part of this method", and that row is left out.
const METADATA_ROWS = [
  ['Registration Method', (m) => m.registration_method],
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
  ['Image Source', (m) => m.image_source],
  ['Image Build', (m) => (m.build ? buildLink(m.build) : undefined)],
  [
    'Serving Routes',
    (m) =>
      m.serving_routes
        ? `POST ${m.serving_routes.predict}, GET ${m.serving_routes.health}, port ${m.serving_routes.port}`
        : undefined,
  ],
  ['Source Location', (m) => m.source_location],
  ['Predictor Check', (m) => (m.predictor_check ? predictorCheckText(m.predictor_check) : undefined)],
  ['Requirements', (m) => (m.requirements ? m.requirements.join(', ') : undefined)],
  ['Original File', (m) => m.original_filename],
  ['File Check', (m) => fileCheckText(m.file_check)],
  ['Vertex Model', (m) => m.vertex_model],
  ['Registered At', (m) => formatTime(m.registered_at)],
]

// The registration steps (five for Method 1, six for Method 2), each with a status chip.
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
  // Work out each row's value, then leave out the rows this method doesn't have.
  const rows = METADATA_ROWS.map(([label, value]) => ({ label, shown: value(metadata) }))
  const shownRows = rows.filter((row) => row.shown !== undefined && row.shown !== null)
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
          {shownRows.map((row) => (
            <TableRow key={row.label}>
              <TableCell sx={{ whiteSpace: 'nowrap' }}>{row.label}</TableCell>
              {/* Empty values (e.g. no description) show "-". */}
              <TableCell sx={{ wordBreak: 'break-word' }}>{row.shown || '-'}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

function RegistrationStatus({ submitting, progressText, result, error }) {
  if (submitting) {
    return (
      <Box sx={{ mb: 3 }}>
        <LinearProgress sx={{ mb: 1 }} />
        <Typography>{progressText}</Typography>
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
      {/* Only pickle checks have scan_complete; Method 2's "other" artifacts don't. */}
      {metadata.file_check.scan_complete === false && (
        <Alert severity="info" sx={{ mb: 2 }}>
          Joblib file: the scan stopped at the embedded numpy data, so only the classes before it were checked.
        </Alert>
      )}
      <MetadataTable metadata={metadata} />
    </Box>
  )
}

export default RegistrationStatus
