// Display only: the filter controls above the log table. The filtering itself is in LogViewer.jsx.
import Box from '@mui/material/Box'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'

// The SDK's four levels; "Error" also covers CRITICAL and above (it is a minimum level).
const SEVERITY_OPTIONS = [
  { value: 'ALL', label: 'All' },
  { value: 'DEBUG', label: 'Debug' },
  { value: 'INFO', label: 'Info' },
  { value: 'WARNING', label: 'Warning' },
  { value: 'ERROR', label: 'Error' },
]

function LogToolbar({
  task,
  onTaskChange,
  taskNames,
  minSeverity,
  onMinSeverityChange,
  searchText,
  onSearchTextChange,
}) {
  return (
    <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 2, mb: 2 }}>
      <TextField
        select
        size="small"
        label="Task"
        value={task}
        onChange={(event) => onTaskChange(event.target.value)}
        sx={{ minWidth: 180 }}
      >
        <MenuItem value="ALL">All tasks</MenuItem>
        {taskNames.map((name) => (
          <MenuItem key={name} value={name}>
            {name}
          </MenuItem>
        ))}
      </TextField>
      <TextField
        select
        size="small"
        label="Minimum severity"
        value={minSeverity}
        onChange={(event) => onMinSeverityChange(event.target.value)}
        sx={{ minWidth: 180 }}
      >
        {SEVERITY_OPTIONS.map((option) => (
          <MenuItem key={option.value} value={option.value}>
            {option.label}
          </MenuItem>
        ))}
      </TextField>
      <TextField
        size="small"
        label="Search messages"
        value={searchText}
        onChange={(event) => onSearchTextChange(event.target.value)}
        sx={{ minWidth: 260 }}
      />
    </Box>
  )
}

export default LogToolbar
