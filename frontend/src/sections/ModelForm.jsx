// Display only: the registration form. State and the upload call stay in ModelRegistry.jsx.
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import CustomModelFiles from './CustomModelFiles.jsx'

// The PRD's list; the backend explains which ones Method 1 can serve.
const FRAMEWORKS = ['Scikit-Learn', 'XGBoost', 'LightGBM', 'CatBoost', 'PyTorch', 'TensorFlow', 'Custom']
const ENVIRONMENTS = ['Dev', 'QA', 'Prod']

// The plain text fields, in the order they appear. Framework and Environment are selects below.
const FIELDS = [
  { name: 'model_name', label: 'Model Name', helper: 'Lowercase ID, e.g. iris-classifier', required: true },
  { name: 'display_name', label: 'Display Name', required: true },
  { name: 'description', label: 'Description', multiline: true },
  { name: 'framework_version', label: 'Framework Version', helper: 'e.g. 1.5.2', required: true },
  {
    name: 'python_version',
    label: 'Python Version',
    helper: 'Python the model was trained with, e.g. 3.11',
    required: true,
  },
  { name: 'owner', label: 'Owner', helper: 'e.g. your email', required: true },
  { name: 'version', label: 'Version', helper: 'e.g. v1, v2', required: true },
  { name: 'labels', label: 'Labels', helper: 'key=value, comma separated, lowercase' },
  { name: 'tags', label: 'Tags', helper: 'comma separated, lowercase' },
]

// A select box for one of the fixed choices (Framework, Environment).
function SelectField({ name, label, options, form, onFieldChange }) {
  return (
    <TextField
      select
      required
      size="small"
      label={label}
      value={form[name]}
      onChange={(event) => onFieldChange(name, event.target.value)}
    >
      {options.map((option) => (
        <MenuItem key={option} value={option}>
          {option}
        </MenuItem>
      ))}
    </TextField>
  )
}

// Method 1's file picker and where the file is stored (unchanged from 4a).
function ModelFileInput({ file, onFileChange }) {
  return (
    <>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 1 }}>
        {/* component="label" makes the whole button open the hidden file picker. */}
        <Button
          variant="outlined"
          component="label"
        >
          Choose model file
          <input
            type="file"
            accept=".pkl,.joblib"
            hidden
            onChange={(event) => onFileChange(event.target.files[0] || null)}
          />
        </Button>
        <Typography>{file ? `${file.name} (${file.size} bytes)` : 'No file chosen'}</Typography>
      </Box>
      <Typography
        variant="caption"
        component="p"
        color="text.secondary"
        sx={{ mb: 2 }}
      >
        Artifact Location is set by the portal: the file is stored as model.pkl / model.joblib under
        registered-models/&lt;model name&gt;/&lt;version&gt;/ in the project bucket.
      </Typography>
    </>
  )
}

function ModelForm({
  form,
  onFieldChange,
  method,
  file,
  onFileChange,
  customFiles,
  onCustomFileChange,
  containerImage,
  onContainerImageChange,
  canSubmit,
  onSubmit,
  submitting,
}) {
  return (
    <Box sx={{ mb: 3 }}>
      {/* Two columns on wider screens, one column on small ones. */}
      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 2, mb: 2 }}>
        {FIELDS.map((field) => (
          <TextField
            key={field.name}
            size="small"
            label={field.label}
            helperText={field.helper}
            required={field.required}
            multiline={field.multiline}
            value={form[field.name]}
            onChange={(event) => onFieldChange(field.name, event.target.value)}
          />
        ))}
        <SelectField
          name="framework"
          label="Framework"
          options={FRAMEWORKS}
          form={form}
          onFieldChange={onFieldChange}
        />
        <SelectField
          name="environment"
          label="Environment"
          options={ENVIRONMENTS}
          form={form}
          onFieldChange={onFieldChange}
        />
      </Box>
      {method === 'file' ? (
        <ModelFileInput
          file={file}
          onFileChange={onFileChange}
        />
      ) : (
        <CustomModelFiles
          customFiles={customFiles}
          onCustomFileChange={onCustomFileChange}
          containerImage={containerImage}
          onContainerImageChange={onContainerImageChange}
        />
      )}
      <Button
        variant="contained"
        onClick={onSubmit}
        disabled={submitting || !canSubmit}
      >
        Register model
      </Button>
    </Box>
  )
}

export default ModelForm
