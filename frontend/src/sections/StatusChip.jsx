// Shared by the runs table, the pipeline details dialog, the deployment table and the endpoint table, so it lives in its own display-only file.
import Chip from '@mui/material/Chip'

// MUI colour for each status; any status not listed here stays grey.
const STATUS_COLORS = {
  SUCCEEDED: 'success',
  FAILED: 'error',
  RUNNING: 'info',
  CANCELLED: 'warning',
  CANCELLING: 'warning',
  DEPLOYED: 'success',
}

function StatusChip({ status }) {
  return <Chip label={status || '-'} color={STATUS_COLORS[status] || 'default'} size="small" />
}

export default StatusChip
