import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import { getModels, registerCustomModel, registerModel } from '../api.js'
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

// Method 2's three files, none chosen yet (keys are the field names POST /api/models/custom reads).
const NO_CUSTOM_FILES = { predictor_file: null, requirements_file: null, artifact_file: null }

const UPLOAD_TEXT = 'Registering... uploading to Cloud Storage and Vertex AI Model Registry (about a minute)'
const BUILD_TEXT = 'Registering... building the container image with Cloud Build can take about 5 minutes'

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
  const [method, setMethod] = useState('file')
  const [file, setFile] = useState(null)
  const [customFiles, setCustomFiles] = useState(NO_CUSTOM_FILES)
  const [containerImage, setContainerImage] = useState('')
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

  function updateCustomFile(name, chosenFile) {
    setCustomFiles({ ...customFiles, [name]: chosenFile })
  }

  // Switching method keeps the metadata form but clears the last result.
  function handleMethodChange(event, newMethod) {
    if (newMethod === null) return // clicking the selected button again gives null
    setMethod(newMethod)
    setResult(null)
    setSubmitError(null)
  }

  // Method 1 sends one model file; Method 2 sends three files and the optional image.
  function sendRegistration() {
    const formData = new FormData()
    Object.entries(form).forEach(([name, value]) => formData.append(name, value))
    if (method === 'file') {
      formData.append('file', file)
      return registerModel(formData)
    }
    Object.entries(customFiles).forEach(([name, chosenFile]) => formData.append(name, chosenFile))
    formData.append('container_image', containerImage)
    return registerCustomModel(formData)
  }

  // The form values stay afterwards, so registering v2 = change Version and submit again.
  function handleSubmit() {
    setSubmitting(true)
    setResult(null)
    setSubmitError(null)
    sendRegistration()
      .then((data) => {
        setResult(data)
        // Reload so a newly registered model shows up in the table.
        loadModels()
      })
      .catch((err) => setSubmitError(err.message))
      .finally(() => setSubmitting(false))
  }

  const canSubmit =
    method === 'file'
      ? file !== null
      : customFiles.predictor_file !== null &&
        customFiles.requirements_file !== null &&
        customFiles.artifact_file !== null
  // Only a Method 2 registration without the user's own image runs a Cloud Build.
  const progressText = method === 'custom' && containerImage.trim() === '' ? BUILD_TEXT : UPLOAD_TEXT

  return (
    <>
      <Typography variant="h4" gutterBottom>
        Model Registry
      </Typography>
      <Typography variant="h6" gutterBottom>
        Register a model
      </Typography>
      <ToggleButtonGroup
        exclusive
        size="small"
        color="primary"
        value={method}
        onChange={handleMethodChange}
        sx={{ mb: 2 }}
      >
        <ToggleButton value="file">Method 1: model file (.pkl / .joblib)</ToggleButton>
        <ToggleButton value="custom">Method 2: custom predictor</ToggleButton>
      </ToggleButtonGroup>
      <ModelForm
        form={form}
        onFieldChange={updateField}
        method={method}
        file={file}
        onFileChange={setFile}
        customFiles={customFiles}
        onCustomFileChange={updateCustomFile}
        containerImage={containerImage}
        onContainerImageChange={setContainerImage}
        canSubmit={canSubmit}
        onSubmit={handleSubmit}
        submitting={submitting}
      />
      <RegistrationStatus
        submitting={submitting}
        progressText={progressText}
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
