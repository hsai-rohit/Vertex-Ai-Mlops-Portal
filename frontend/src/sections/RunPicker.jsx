// Shared by Cost Analysis and the Log Viewer, so it lives in its own display-only file.
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'

function RunPicker({ runs, selectedJobId, onChange, disabled }) {
  return (
    <TextField
      select
      size="small"
      label="Pipeline run"
      value={selectedJobId}
      onChange={(event) => onChange(event.target.value)}
      // Disabled while the selected run's data is loading, so a slow answer
      // for an old run can never overwrite a newer one.
      disabled={disabled}
      sx={{ minWidth: 420, mb: 2 }}
    >
      {runs.map((run) => (
        <MenuItem key={run.job_id} value={run.job_id}>
          {`${run.job_id} (${run.status})`}
        </MenuItem>
      ))}
    </TextField>
  )
}

export default RunPicker
