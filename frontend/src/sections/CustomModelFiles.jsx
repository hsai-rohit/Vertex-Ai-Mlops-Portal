// Display only: the Method 2 file pickers and container image field. State stays in ModelRegistry.jsx.
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'

// The three files Method 2 needs; name is the field name POST /api/models/custom reads.
const FILE_INPUTS = [
  { name: 'predictor_file', label: 'Choose predictor.py', accept: '.py' },
  { name: 'requirements_file', label: 'Choose requirements.txt', accept: '.txt' },
  // Any file type: the model artifact can be .txt, .json, .pkl, ...
  { name: 'artifact_file', label: 'Choose model artifact' },
]

function CustomModelFiles({ customFiles, onCustomFileChange, containerImage, onContainerImageChange }) {
  return (
    <Box sx={{ mb: 1 }}>
      {FILE_INPUTS.map((input) => {
        const file = customFiles[input.name]
        return (
          <Box
            key={input.name}
            sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 1 }}
          >
            {/* component="label" makes the whole button open the hidden file picker. */}
            <Button
              variant="outlined"
              component="label"
            >
              {input.label}
              <input
                type="file"
                accept={input.accept}
                hidden
                onChange={(event) => onCustomFileChange(input.name, event.target.files[0] || null)}
              />
            </Button>
            <Typography>{file ? `${file.name} (${file.size} bytes)` : 'No file chosen'}</Typography>
          </Box>
        )
      })}
      <TextField
        size="small"
        fullWidth
        label="Container image (optional)"
        helperText="Artifact Registry image, e.g. asia-south1-docker.pkg.dev/<project>/<repo>/<image>:<tag>"
        value={containerImage}
        onChange={(event) => onContainerImageChange(event.target.value)}
        sx={{ mt: 1, mb: 1 }}
      />
      <Typography
        variant="caption"
        component="p"
        color="text.secondary"
        sx={{ mb: 1 }}
      >
        predictor.py must define load(artifacts_dir) and predict(model, instances). requirements.txt pins
        every package with == (including the framework at its Framework Version). Leave the image empty and
        the portal builds one with Cloud Build; your own image must answer GET /health and POST /predict on
        port 8080. Files are stored under registered-models/&lt;model name&gt;/&lt;version&gt;/ (artifacts/
        and source/).
      </Typography>
    </Box>
  )
}

export default CustomModelFiles
