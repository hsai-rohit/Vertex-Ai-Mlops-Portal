// Display-only: estimated cost per pipeline from the stored runs (Part 9c).
// No fetching or state; CostAnalysis loads it once and passes it in.
import Alert from '@mui/material/Alert'
import CircularProgress from '@mui/material/CircularProgress'
import Paper from '@mui/material/Paper'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { formatCost } from '../format.js'

function PerPipelineTable({ pipelines, currency }) {
  return (
    <TableContainer component={Paper}>
      <Table size="small" sx={{ whiteSpace: 'nowrap' }}>
        <TableHead>
          <TableRow>
            <TableCell>Pipeline</TableCell>
            <TableCell>Runs</TableCell>
            <TableCell>Total estimated cost</TableCell>
            <TableCell>Average per run</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {pipelines.map((row) => (
            <TableRow key={row.pipeline_name}>
              <TableCell>{row.pipeline_name}</TableCell>
              <TableCell>{row.runs}</TableCell>
              <TableCell>{formatCost(row.total_cost, currency)}</TableCell>
              <TableCell>{formatCost(row.average_cost, currency)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

// Error, spinner, empty, or the table - whichever fits.
function PerPipelineState({ data, error }) {
  if (error) return <Alert severity="error">{error}</Alert>
  if (!data) return <CircularProgress size={24} />
  if (data.pipelines.length === 0) {
    return <Typography>No runs stored yet. Click Refresh on the Pipeline Dashboard.</Typography>
  }
  // Runs saved before Part 9c have no estimate; SUM and AVG leave them out, so say so.
  const missing = data.pipelines.some((row) => row.runs_without_estimate > 0)
  return (
    <>
      {missing && (
        <Alert severity="warning" sx={{ mb: 1 }}>
          Some runs were stored without an estimate and are left out of the totals. Delete runs.db and click
          Refresh to store them again.
        </Alert>
      )}
      <PerPipelineTable pipelines={data.pipelines} currency={data.currency} />
    </>
  )
}

function CostPerPipeline({ data, error }) {
  return (
    <>
      <Typography variant="h6" sx={{ mt: 3 }}>
        Estimated cost per pipeline: all stored runs
      </Typography>
      <Typography variant="body2" color="text.secondary" gutterBottom>
        Same estimate formula as the per-run cost above, saved when each run is stored.
      </Typography>
      <PerPipelineState data={data} error={error} />
    </>
  )
}

export default CostPerPipeline
