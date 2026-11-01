// Display only: shows the registered models it is given. Loading stays in ModelRegistry.jsx.
import Paper from '@mui/material/Paper'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import { formatLabels, formatTime } from '../format.js'

// "v2 (#2)": the version names the user chose, then Vertex's own version number.
function versionText(model) {
  return `${model.version_aliases.join(', ')} (#${model.version_id})`
}

const MODEL_COLUMNS = [
  { label: 'Model Name', render: (model) => model.model_name },
  { label: 'Display Name', render: (model) => model.display_name },
  { label: 'Version', render: versionText },
  { label: 'Framework', render: (model) => model.framework },
  { label: 'Environment', render: (model) => model.environment },
  { label: 'Labels', render: (model) => formatLabels(model.labels) },
  { label: 'Tags', render: (model) => (model.tags.length > 0 ? model.tags.join(', ') : '-') },
  { label: 'Owner / versions info', render: (model) => model.version_description },
  { label: 'Artifact Location', render: (model) => model.artifact_uri },
  { label: 'Serving Container', render: (model) => model.serving_image },
  { label: 'Registered', render: (model) => formatTime(model.version_create_time) },
]

function ModelTable({ models }) {
  return (
    // Paper container scrolls sideways; nowrap keeps each cell on one line.
    <TableContainer component={Paper}>
      <Table size="small" sx={{ whiteSpace: 'nowrap' }}>
        <TableHead>
          <TableRow>
            {MODEL_COLUMNS.map((column) => (
              <TableCell key={column.label}>{column.label}</TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {models.map((model) => (
            <TableRow key={model.model_name}>
              {MODEL_COLUMNS.map((column) => (
                <TableCell key={column.label}>{column.render(model)}</TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

export default ModelTable
