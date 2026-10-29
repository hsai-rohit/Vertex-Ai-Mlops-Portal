// Display-only: cost trends of all pipeline runs from the billing export. No fetching
// or state; CostAnalysis loads the trends once and passes them in.
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { downloadCsv } from '../csv.js'

// One bar chart (daily or monthly). Bars are in the export currency; the tooltip adds USD.
function TrendChart({ title, data, xKey, currency, formatCost, caption }) {
  return (
    <Paper sx={{ p: 2, flex: '1 1 420px' }}>
      <Typography variant="subtitle1">{title}</Typography>
      <ResponsiveContainer width="100%" height={260}>
        <BarChart data={data}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey={xKey} />
          <YAxis width={80} tickFormatter={(value) => formatCost(value, currency)} />
          <Tooltip
            formatter={(value, name, item) => [
              `${formatCost(value, currency)} (≈ ${formatCost(item.payload.cost_usd, 'USD')})`,
              'Cost',
            ]}
          />
          {/* MUI's primary blue, so the charts match the rest of the page. */}
          <Bar dataKey="cost" fill="#1976d2" />
        </BarChart>
      </ResponsiveContainer>
      {caption && (
        <Typography variant="caption" color="text.secondary">
          {caption}
        </Typography>
      )}
    </Paper>
  )
}

function PipelineTable({ perPipeline, currency, formatCost }) {
  return (
    <TableContainer component={Paper}>
      <Table size="small" sx={{ whiteSpace: 'nowrap' }}>
        <TableHead>
          <TableRow>
            <TableCell>Pipeline</TableCell>
            <TableCell>Runs</TableCell>
            <TableCell>Cost</TableCell>
            <TableCell>≈ USD</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {perPipeline.map((entry) => (
            <TableRow key={entry.pipeline}>
              <TableCell>{entry.pipeline}</TableCell>
              <TableCell>{entry.runs}</TableCell>
              <TableCell>{formatCost(entry.cost, currency)}</TableCell>
              <TableCell>{formatCost(entry.cost_usd, 'USD')}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

function exportDailyTrend(trends) {
  downloadCsv('daily-cost-trend.csv', trends.daily, [
    { label: 'Date', value: (day) => day.date },
    { label: `Cost (${trends.currency})`, value: (day) => day.cost },
    { label: 'Cost (USD)', value: (day) => day.cost_usd },
  ])
}

function TrendsContent({ trends, formatCost }) {
  const currency = trends.currency
  return (
    <>
      <Button variant="outlined" size="small" onClick={() => exportDailyTrend(trends)} sx={{ mb: 2 }}>
        Export CSV
      </Button>
      <Stack direction="row" spacing={2} useFlexGap sx={{ flexWrap: 'wrap', mb: 2 }}>
        <TrendChart
          title="Daily cost"
          data={trends.daily}
          xKey="date"
          currency={currency}
          formatCost={formatCost}
          // Days without cost are left out by the backend, so gaps are not drawn.
          caption="Only days with billing rows are shown."
        />
        <TrendChart
          title="Monthly cost"
          data={trends.monthly}
          xKey="month"
          currency={currency}
          formatCost={formatCost}
        />
      </Stack>
      <Typography variant="subtitle1">Cost per pipeline</Typography>
      <PipelineTable perPipeline={trends.per_pipeline} currency={currency} formatCost={formatCost} />
    </>
  )
}

// Error, spinner, not configured, empty, or the trends - whichever fits.
function TrendsState({ trends, error, formatCost }) {
  if (error) return <Alert severity="error">{error}</Alert>
  if (!trends) return <CircularProgress size={24} />
  if (!trends.billing_export_configured) {
    return <Alert severity="info">Cost trends need a BigQuery billing export (not configured).</Alert>
  }
  if (trends.daily.length === 0) return <Typography>No billing rows in the last 90 days</Typography>
  return <TrendsContent trends={trends} formatCost={formatCost} />
}

function CostTrends({ trends, error, formatCost }) {
  return (
    <>
      <Typography variant="h6" sx={{ mt: 3 }}>
        Cost trends: all pipeline runs (UTC)
      </Typography>
      <TrendsState trends={trends} error={error} formatCost={formatCost} />
    </>
  )
}

export default CostTrends
