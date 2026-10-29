// Display-only: the exact cost from the billing export (PRD Approach 1) and how it
// compares with the estimate. No fetching or state; CostBreakdown passes everything in.
import Alert from '@mui/material/Alert'
import Typography from '@mui/material/Typography'
import { formatTime } from '../format.js'
import { CardRow, SummaryCard } from './SummaryCard.jsx'

// 30.4107 -> "+30.41%". The sign shows which way the estimate is off.
function formatPercent(value) {
  if (value === null || value === undefined) return 'Not available'
  return new Intl.NumberFormat(undefined, {
    style: 'percent',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
    signDisplay: 'exceptZero',
  }).format(value / 100)
}

// "≈ $0.0368 · ₹3.5302 covered by credits" (the credits part only if there are any).
function actualCaption(actual, formatCost) {
  const usd = `≈ ${formatCost(actual.total_cost_usd, 'USD')}`
  if (actual.credits === 0) return usd
  // Credits are negative in the export; show the amount they paid as a positive number.
  return `${usd} · ${formatCost(-actual.credits, actual.currency)} covered by credits`
}

function ActualCards({ cost, formatCost }) {
  const actual = cost.actual
  const money = (value) => formatCost(value, actual.currency)
  return (
    <>
      <CardRow>
        <SummaryCard
          title="Actual Cost"
          value={money(actual.total_cost)}
          caption={actualCaption(actual, formatCost)}
        />
        <SummaryCard
          title="Compute Cost"
          value={money(actual.compute_cost)}
          caption="Includes the pipeline run fee"
        />
        <SummaryCard title="Storage Cost" value={money(actual.storage_cost)} />
        <SummaryCard title="Network Cost" value={money(actual.network_cost)} />
        <SummaryCard title="Accelerator Cost" value={money(actual.accelerator_cost)} />
      </CardRow>
      <CardRow>
        <SummaryCard title="Currency" value={actual.currency} />
        <SummaryCard
          title="Billing Period"
          value={actual.billing_period}
          caption={`${formatTime(actual.usage_start)} – ${formatTime(actual.usage_end)}`}
        />
        {/* Compared in USD, the only currency both numbers share. */}
        <SummaryCard
          title="Difference"
          value={formatCost(cost.difference, 'USD', true)}
          caption="Estimate − actual, in USD"
        />
        <SummaryCard
          title="Percentage Error"
          value={formatPercent(cost.percent_error)}
          caption="Positive = estimate higher than actual"
        />
      </CardRow>
    </>
  )
}

// Alert or cards, whichever fits: billing error, no rows yet, or the actual cost.
function ActualCostContent({ cost, formatCost }) {
  // The estimate above stays visible, so a billing problem only shows a warning here.
  if (cost.actual_error) return <Alert severity="warning">{cost.actual_error}</Alert>
  if (!cost.actual) {
    return (
      <Alert severity="info">
        No billing rows for this run yet (the billing export can lag up to a day behind a run).
      </Alert>
    )
  }
  return <ActualCards cost={cost} formatCost={formatCost} />
}

function ActualCostCards({ cost, formatCost }) {
  // CostAnalysis already shows the "not configured" info Alert, so nothing here.
  if (!cost.billing_export_configured) return null
  return (
    <>
      <Typography variant="h6" sx={{ mt: 3 }}>
        Exact cost from billing export (Approach 1)
      </Typography>
      <ActualCostContent cost={cost} formatCost={formatCost} />
    </>
  )
}

export default ActualCostCards
