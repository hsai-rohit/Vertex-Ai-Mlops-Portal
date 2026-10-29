// Display-only: shows one run's cost. No fetching or state; CostAnalysis passes everything in.
import Chip from '@mui/material/Chip'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { formatDuration } from '../format.js'

// MUI colour and a one-line explanation for each confidence level (set in backend/costs.py).
const CONFIDENCE_COLORS = { High: 'success', Medium: 'warning', Low: 'error' }
const CONFIDENCE_CAPTIONS = {
  High: 'Run finished and all prices are known',
  Medium: 'Run still going: this is the cost so far',
  Low: 'A machine type is missing from the pricing table',
}

// 8.923 -> "8.92%"
function formatPercent(value) {
  if (value === null || value === undefined) return 'Not available'
  return `${value.toFixed(2)}%`
}

// One summary card. value can be text or a component (the confidence chip).
function SummaryCard({ title, value, caption }) {
  return (
    // flex lets the cards share a row and wrap onto the next line on narrow screens.
    <Paper sx={{ p: 2, flex: '1 1 180px' }}>
      <Typography variant="body2" color="text.secondary">
        {title}
      </Typography>
      <Typography variant="h5" component="div">
        {value}
      </Typography>
      {caption && (
        <Typography variant="caption" color="text.secondary">
          {caption}
        </Typography>
      )}
    </Paper>
  )
}

function CardRow({ children }) {
  return (
    <Stack direction="row" spacing={2} useFlexGap sx={{ flexWrap: 'wrap', mb: 2 }}>
      {children}
    </Stack>
  )
}

// One entry per table column. Header and cells are both built from this list.
// money(value) formats a cost in the run's currency.
const TASK_COLUMNS = [
  { label: 'Task', render: (task) => task.task_name },
  { label: 'Machine Type', render: (task) => task.machine_type || '-' },
  { label: 'Runtime', render: (task) => formatDuration(task.duration_seconds) },
  { label: 'Compute', render: (task, money) => money(task.compute_cost) },
  { label: 'Accelerator', render: (task, money) => money(task.accelerator_cost) },
  { label: 'Storage', render: (task, money) => money(task.storage_cost) },
  { label: 'Total', render: (task, money) => money(task.total_cost) },
  { label: 'Price known', render: (task) => (task.price_known ? 'Yes' : 'No') },
]

function TaskCostTable({ tasks, money }) {
  return (
    <TableContainer component={Paper}>
      <Table size="small" sx={{ whiteSpace: 'nowrap' }}>
        <TableHead>
          <TableRow>
            {TASK_COLUMNS.map((column) => (
              <TableCell key={column.label}>{column.label}</TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {tasks.map((task) => (
            <TableRow key={task.task_name}>
              {TASK_COLUMNS.map((column) => (
                <TableCell key={column.label}>{column.render(task, money)}</TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

function CostBreakdown({ cost, formatCost }) {
  const money = (value) => formatCost(value, cost.currency)
  const confidenceChip = (
    <Chip label={cost.confidence} color={CONFIDENCE_COLORS[cost.confidence] || 'default'} />
  )
  return (
    <>
      <CardRow>
        <SummaryCard title="Estimated Cost" value={money(cost.estimated_cost)} />
        <SummaryCard
          title="Compute Cost"
          value={money(cost.compute_cost)}
          caption="Includes the pipeline run fee"
        />
        <SummaryCard title="Accelerator Cost" value={money(cost.accelerator_cost)} />
        <SummaryCard title="Storage Cost" value={money(cost.storage_cost)} />
        <SummaryCard
          title="Estimation Confidence"
          value={confidenceChip}
          caption={CONFIDENCE_CAPTIONS[cost.confidence]}
        />
      </CardRow>
      <CardRow>
        <SummaryCard title="Actual Cost" value={money(cost.actual_cost)} />
        <SummaryCard title="Difference" value={money(cost.difference)} />
        <SummaryCard title="Percentage Error" value={formatPercent(cost.percent_error)} />
      </CardRow>
      <Typography variant="h6" sx={{ mt: 3 }}>
        Cost per step
      </Typography>
      <TaskCostTable tasks={cost.tasks} money={money} />
    </>
  )
}

export default CostBreakdown
