import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import { getModels, registerModel } from '../api.js'
import ModelForm from './ModelForm.jsx'
import ModelTable from './ModelTable.jsx'
import RegistrationStatus from './RegistrationStatus.jsx'

// Starting values of the registration form (same keys the backend's POST /api/models reads).
const EMPTY_FORM = {
  model_name: '',
  display_name: '',
  description: '',
  framework: 'Scikit-Learn',
  framework_version: '',
  python_version: '',
  labels: '',
  tags: '',
  owner: '',
  version: 'v1',
  environment: 'Dev',
}

// Spinner, error, empty message or the table - whichever fits the current state.
function ModelListContent({ models, loading, error }) {
  if (loading) return <CircularProgress />
  if (error) return <Alert severity="error">{error}</Alert>
  if (models.length === 0) return <Typography>No models registered yet</Typography>
  return <ModelTable models={models} />
}

function ModelRegistry() {
  const [models, setModels] = useState([])
  const [modelsLoading, setModelsLoading] = useState(true)
  const [listError, setListError] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [file, setFile] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState(null)
  const [submitError, setSubmitError] = useState(null)

  // Fetch the models. Only sets state after the request finishes, so it is safe to call from useEffect.
  function loadModels() {
    getModels()
      .then((data) => setModels(data))
      .catch((err) => setListError(err.message))
      .finally(() => setModelsLoading(false))
  }

  // Refresh button: show the spinner and clear any old error, then fetch again.
  function handleRefresh() {
    setModelsLoading(true)
    setListError(null)
    loadModels()
  }

  // Load the list once when the section opens.
  useEffect(() => {
    loadModels()
  }, [])

  function updateField(name, value) {
    setForm({ ...form, [name]: value })
  }

  // The form values stay afterwards, so registering v2 = change Version and submit again.
  function handleSubmit() {
    const formData = new FormData()
    formData.append('file', file)
    Object.entries(form).forEach(([name, value]) => formData.append(name, value))
    setSubmitting(true)
    setResult(null)
    setSubmitError(null)
    registerModel(formData)
      .then((data) => {
        setResult(data)
        // Reload so a newly registered model shows up in the table.
        loadModels()
      })
      .catch((err) => setSubmitError(err.message))
      .finally(() => setSubmitting(false))
  }

  return (
    <>
      <Typography variant="h4" gutterBottom>
        Model Registry
      </Typography>
      <Typography variant="h6" gutterBottom>
        Register a model (Method 1: upload a .pkl or .joblib file)
      </Typography>
      <ModelForm
        form={form}
        onFieldChange={updateField}
        file={file}
        onFileChange={setFile}
        onSubmit={handleSubmit}
        submitting={submitting}
      />
      <RegistrationStatus
        submitting={submitting}
        result={result}
        error={submitError}
      />
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mt: 4, mb: 2 }}>
        <Typography variant="h6">Registered models</Typography>
        <Button
          variant="outlined"
          onClick={handleRefresh}
          disabled={modelsLoading}
        >
          Refresh
        </Button>
      </Box>
      <ModelListContent
        models={models}
        loading={modelsLoading}
        error={listError}
      />
    </>
  )
}

export default ModelRegistry
