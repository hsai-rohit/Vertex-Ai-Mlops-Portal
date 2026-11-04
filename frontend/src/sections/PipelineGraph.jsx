// Display-only execution graph for one pipeline run: task boxes in columns, in dependency order.
import { Fragment } from 'react'
import Box from '@mui/material/Box'
import Paper from '@mui/material/Paper'
import Typography from '@mui/material/Typography'
import StatusChip from './StatusChip.jsx'

// Give each task a column number. A task can only start after everything it
// depends on, so it goes one column to the right of its latest dependency.
function taskLevels(tasks) {
  const names = tasks.map((task) => task.task_name)
  const levels = {}
  names.forEach((name) => (levels[name] = 0))
  // Repeat once per task: enough passes for the longest possible chain.
  for (let pass = 0; pass < tasks.length; pass++) {
    for (const task of tasks) {
      for (const dep of task.depends_on || []) {
        // Skip names we don't know, so bad data can't crash the dialog.
        if (dep in levels) {
          levels[task.task_name] = Math.max(levels[task.task_name], levels[dep] + 1)
        }
      }
    }
  }
  return levels
}

function TaskBox({ task }) {
  const deps = task.depends_on || []
  return (
    <Paper variant="outlined" sx={{ p: 1, minWidth: 140 }}>
      <Typography variant="body2" sx={{ fontWeight: 'bold', mb: 0.5 }}>
        {task.task_name}
      </Typography>
      {/* Without drawn lines, list the inputs when a task joins two branches. */}
      {deps.length > 1 && (
        <Typography variant="caption" component="div" color="text.secondary">
          after: {deps.join(', ')}
        </Typography>
      )}
      <StatusChip status={task.status} />
    </Paper>
  )
}

function PipelineGraph({ tasks }) {
  if (!tasks || tasks.length === 0) {
    return null
  }
  const levels = taskLevels(tasks)
  const columnCount = Math.max(...Object.values(levels)) + 1
  const columns = Array.from({ length: columnCount }, () => [])
  tasks.forEach((task) => columns[levels[task.task_name]].push(task))

  return (
    <Box sx={{ display: 'flex', gap: 2, alignItems: 'center', overflowX: 'auto', py: 1 }}>
      {columns.map((column, index) => (
        <Fragment key={index}>
          {index > 0 && <Typography color="text.secondary">→</Typography>}
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
            {column.map((task) => (
              <TaskBox key={task.task_name} task={task} />
            ))}
          </Box>
        </Fragment>
      ))}
    </Box>
  )
}

export default PipelineGraph
