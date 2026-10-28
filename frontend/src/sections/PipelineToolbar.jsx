import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'

// Vertex AI pipeline states for the Status filter. The backend strips the
// "PIPELINE_STATE_" prefix, so these match the status values it sends.
const STATUSES = ['PENDING', 'QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLING', 'CANCELLED', 'PAUSED']

// Controls above the table. Shown in every state so Refresh can retry after an error.
function PipelineToolbar({
  searchText,
  onSearchTextChange,
  status,
  onStatusChange,
  fromDate,
  onFromDateChange,
  toDate,
  onToDateChange,
  newestFirst,
  onNewestFirstChange,
  loading,
  onRefresh,
}) {
  return (
    <Stack direction="row" spacing={2} sx={{ flexWrap: 'wrap', alignItems: 'center', mb: 2 }}>
      <TextField
        size="small"
        label="Search pipeline name"
        value={searchText}
        onChange={(event) => onSearchTextChange(event.target.value)}
      />
      <TextField
        select
        size="small"
        label="Status"
        value={status}
        onChange={(event) => onStatusChange(event.target.value)}
        sx={{ minWidth: 150 }}
      >
        <MenuItem value="ALL">All</MenuItem>
        {STATUSES.map((name) => (
          <MenuItem key={name} value={name}>
            {name}
          </MenuItem>
        ))}
      </TextField>
      {/* shrink: true keeps the label from covering the date. */}
      <TextField
        type="date"
        size="small"
        label="Created from"
        value={fromDate}
        onChange={(event) => onFromDateChange(event.target.value)}
        slotProps={{ inputLabel: { shrink: true } }}
      />
      <TextField
        type="date"
        size="small"
        label="Created to"
        value={toDate}
        onChange={(event) => onToDateChange(event.target.value)}
        slotProps={{ inputLabel: { shrink: true } }}
      />
      {/* The label shows the current order. */}
      <Button variant="outlined" onClick={() => onNewestFirstChange(!newestFirst)}>
        {newestFirst ? 'Newest first' : 'Oldest first'}
      </Button>
      <Button variant="contained" onClick={onRefresh} disabled={loading}>
        Refresh
      </Button>
    </Stack>
  )
}

export default PipelineToolbar
