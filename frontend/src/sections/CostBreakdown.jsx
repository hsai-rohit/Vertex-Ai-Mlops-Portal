// Display-only: shows one run's cost. No fetching or state; CostAnalysis passes everything in.
import Button from '@mui/material/Button'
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
import { downloadCsv } from '../csv.js'
import { formatDuration } from '../format.js'
import ActualCostCards from './ActualCostCards.jsx'
import { CardRow, SummaryCard } from './SummaryCard.jsx'

// MUI colour and a one-line explanation for each confidence level (set in backend/costs.py).
const CONFIDENCE_COLORS = { High: 'success', Medium: 'warning', Low: 'error' }
const CONFIDENCE_CAPTIONS = {
  High: 'Run finished and all prices are known',
  Medium: 'Run still going: this is the cost so far',
  Low: 'A machine type is missing from the pricing table',
}

// One entry per table column. Header and cells are both built from this list.
// money(value) formats a cost in the run's currency; usd(value) in USD.
// Both show "-" for an empty cell (e.g. the Run level row has no machine or runtime).
const TASK_COLUMNS = [
  { label: 'Task', render: (task) => task.task_name },
  { label: 'Machine Type', render: (task) => task.machine_type || '-' },
  { label: 'Runtime', render: (task) => formatDuration(task.duration_seconds) },
  { label: 'Compute', render: (task, money) => money(task.compute_cost) },
  { label: 'Accelerator', render: (task, money) => money(task.accelerator_cost) },
  { label: 'Storage', render: (task, money) => money(task.storage_cost) },
  { label: 'Estimated', render: (task, money) => money(task.total_cost) },
  // USD, so it compares with Estimated row by row.
  { label: 'Actual (allocated)', render: (task, money, usd) => usd(task.actual_cost_usd) },
  {
    label: 'Price known',
    render: (task) => {
      if (task.price_known === undefined) return '-'
      return task.price_known ? 'Yes' : 'No'
    },
  },
]

// The estimated steps, each with its allocated actual cost, plus a "Run level" row
// for the pipeline fee, so both money columns add up to their total cards.
// Used by both the table and the CSV export, so they always show the same rows.
function tableRows(cost) {
  const actualTasks = cost.actual ? cost.actual.tasks : []
  // Both actual amounts of one step: export currency (for the CSV) and USD.
  const actualOf = (name) => {
    const entry = actualTasks.find((item) => item.task_name === name)
    return { actual_cost: entry?.actual_cost, actual_cost_usd: entry?.actual_cost_usd }
  }
  const rows = cost.tasks.map((task) => ({ ...task, ...actualOf(task.task_name) }))
  rows.push({ task_name: 'Run level', total_cost: cost.pipeline_run_fee, ...actualOf('Run level') })
  return rows
}

function exportStepCosts(cost) {
  // Without an actual cost these columns stay empty (csv.js writes undefined as an empty cell).
  const actualCurrency = cost.actual ? cost.actual.currency : 'export currency'
  downloadCsv(`cost-per-step-${cost.job_id}.csv`, tableRows(cost), [
    { label: 'Task', value: (row) => row.task_name },
    { label: 'Machine Type', value: (row) => row.machine_type },
    { label: 'Runtime (s)', value: (row) => row.duration_seconds },
    { label: 'Estimated (USD)', value: (row) => row.total_cost },
    { label: `Actual allocated (${actualCurrency})`, value: (row) => row.actual_cost },
    { label: 'Actual allocated (USD)', value: (row) => row.actual_cost_usd },
  ])
}

function TaskCostTable({ rows, money, usd }) {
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
          {rows.map((task) => (
            <TableRow key={task.task_name}>
              {TASK_COLUMNS.map((column) => (
                <TableCell key={column.label}>{column.render(task, money, usd)}</TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

// Formats a table cell, or "-" when the cell has no value.
function cellFormatter(formatCost, currency) {
  return (value) => (value === null || value === undefined ? '-' : formatCost(value, currency))
}

function CostBreakdown({ cost, formatCost }) {
  const money = (value) => formatCost(value, cost.currency)
  const confidenceChip = (
    <Chip label={cost.confidence} color={CONFIDENCE_COLORS[cost.confidence] || 'default'} />
  )
  return (
    <>
      <Typography variant="h6">Estimated cost (Approach 2)</Typography>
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
      <ActualCostCards cost={cost} formatCost={formatCost} />
      <Stack direction="row" spacing={2} sx={{ mt: 3, mb: 1, alignItems: 'center' }}>
        <Typography variant="h6">Cost per step</Typography>
        <Button variant="outlined" size="small" onClick={() => exportStepCosts(cost)}>
          Export CSV
        </Button>
      </Stack>
      <TaskCostTable
        rows={tableRows(cost)}
        money={cellFormatter(formatCost, cost.currency)}
        usd={cellFormatter(formatCost, 'USD')}
      />
      {cost.actual && (
        <Typography variant="caption" color="text.secondary">
          Billing doesn't split by step, so the run's actual cost is shared out by each
          step's estimated share. The run fee is billed once per run (Run level).
        </Typography>
      )}
    </>
  )
}

export default CostBreakdown
