// CSV export, shared by the per-step cost table and the daily cost trend.
// Numbers are written unrounded so a spreadsheet adds them up exactly; the screen rounds.

// Quote every cell, so commas or quotes inside a value can't break the columns.
function csvCell(value) {
  if (value === null || value === undefined) return '""'
  return `"${String(value).replaceAll('"', '""')}"`
}

// columns = [{ label: 'Date', value: (row) => row.date }, ...]
export function toCsv(rows, columns) {
  const header = columns.map((column) => csvCell(column.label)).join(',')
  const lines = rows.map((row) => columns.map((column) => csvCell(column.value(row))).join(','))
  return [header, ...lines].join('\n')
}

// Turn the rows into a file and let the browser save it, so no backend route is needed.
export function downloadCsv(filename, rows, columns) {
  const blob = new Blob([toCsv(rows, columns)], { type: 'text/csv' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}
