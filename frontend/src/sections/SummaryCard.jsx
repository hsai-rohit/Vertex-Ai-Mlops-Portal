// Shared by CostBreakdown and ActualCostCards, so it lives in its own display-only file.
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'

// One summary card. value can be text or a component (the confidence chip).
export function SummaryCard({ title, value, caption }) {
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

export function CardRow({ children }) {
  return (
    <Stack direction="row" spacing={2} useFlexGap sx={{ flexWrap: 'wrap', mb: 2 }}>
      {children}
    </Stack>
  )
}
