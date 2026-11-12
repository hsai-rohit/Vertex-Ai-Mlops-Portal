import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import { getPipelineRuns, refreshPipelineRuns } from '../api.js'
import PipelineDetails from './PipelineDetails.jsx'
import PipelineTable from './PipelineTable.jsx'
import PipelineToolbar from './PipelineToolbar.jsx'

// Part 9b: filtering, sorting and paging happen in the backend's database, so this
// only builds the query. A date filter is a local day; the backend compares UTC
// times, so each day is turned into its first and last moment in UTC.
// Adding the time makes JavaScript read the date in local time ("2026-10-27" alone would be UTC).
function buildQuery(filters, page, pageSize) {
  return {
    page,
    page_size: pageSize,
    search: filters.searchText.trim(),
    status: filters.status,
    from_time: filters.fromDate ? new Date(filters.fromDate + 'T00:00:00').toISOString() : '',
    to_time: filters.toDate ? new Date(filters.toDate + 'T23:59:59.999').toISOString() : '',
    newest_first: filters.newestFirst,
  }
}

// One line saying what the last Refresh did, so the demo can show finished runs are skipped.
function RefreshSummary({ result, onClose }) {
  if (!result) return null
  return (
    <Alert severity="success" onClose={onClose} sx={{ mb: 2 }}>
      Refresh: {result.new_runs} new, {result.updated_runs} updated, {result.skipped_finished} finished
      runs skipped ({result.vertex_calls} Vertex AI calls)
    </Alert>
  )
}

// Spinner, error, empty message or the table - whichever fits the current state.
function PipelineContent({ loading, error, page, ...tableProps }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  if (tableProps.total === 0) {
    return <Typography>No pipeline runs match. If nothing is stored yet, click Refresh to load runs from Vertex AI.</Typography>
  }
  return <PipelineTable page={page} {...tableProps} />
}

function PipelineDashboard() {
  const [runs, setRuns] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [refreshResult, setRefreshResult] = useState(null)
  const [error, setError] = useState(null)
  const [filters, setFilters] = useState({ searchText: '', status: 'ALL', fromDate: '', toDate: '', newestFirst: true })
  // Goes up by 1 after each Refresh, so the effect below loads the current page again.
  const [reloadCount, setReloadCount] = useState(0)
  // job_id of the run whose details dialog is open (null = no dialog open).
  const [selectedJobId, setSelectedJobId] = useState(null)

  // Load the current page from the backend's database (no Vertex AI call) whenever
  // the filters, the page or the page size change. State is only set after the request finishes.
  useEffect(() => {
    // If the user changes page again before this answer arrives, ignore this (older) answer.
    let ignore = false
    getPipelineRuns(buildQuery(filters, page, pageSize))
      .then((data) => {
        if (ignore) return
        setRuns(data.runs)
        setTotal(data.total)
        setError(null)
      })
      .catch((err) => !ignore && setError(err.message))
      .finally(() => !ignore && setLoading(false))
    return () => {
      ignore = true
    }
  }, [filters, page, pageSize, reloadCount])

  // A new filter means different matching runs, so go back to the first page.
  function changeFilter(name) {
    return (value) => {
      setFilters({ ...filters, [name]: value })
      setPage(0)
    }
  }

  // Refresh button: the backend fetches only new and unfinished runs, then the page reloads.
  function handleRefresh() {
    setRefreshing(true)
    setError(null)
    refreshPipelineRuns()
      .then((result) => {
        setRefreshResult(result)
        setReloadCount(reloadCount + 1)
      })
      .catch((err) => setError(err.message))
      .finally(() => setRefreshing(false))
  }

  return (
    <>
      <Typography variant="h4" gutterBottom>
        Pipeline Dashboard
      </Typography>
      <PipelineToolbar
        searchText={filters.searchText}
        onSearchTextChange={changeFilter('searchText')}
        status={filters.status}
        onStatusChange={changeFilter('status')}
        fromDate={filters.fromDate}
        onFromDateChange={changeFilter('fromDate')}
        toDate={filters.toDate}
        onToDateChange={changeFilter('toDate')}
        newestFirst={filters.newestFirst}
        onNewestFirstChange={changeFilter('newestFirst')}
        loading={refreshing}
        onRefresh={handleRefresh}
      />
      <RefreshSummary result={refreshResult} onClose={() => setRefreshResult(null)} />
      <PipelineContent
        loading={loading}
        error={error}
        runs={runs}
        total={total}
        page={page}
        pageSize={pageSize}
        onPageChange={setPage}
        onPageSizeChange={(size) => {
          setPageSize(size)
          setPage(0)
        }}
        onRunClick={setSelectedJobId}
      />
      {/* key = a fresh dialog (fresh state) for every run, so it never shows the previous run's data. */}
      {selectedJobId && (
        <PipelineDetails key={selectedJobId} jobId={selectedJobId} onClose={() => setSelectedJobId(null)} />
      )}
    </>
  )
}

export default PipelineDashboard
