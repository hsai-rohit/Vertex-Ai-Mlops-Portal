// Display only: the deploy form. State, form rules and the deploy call stay in ModelDeployment.jsx.
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import FormHelperText from '@mui/material/FormHelperText'
import MenuItem from '@mui/material/MenuItem'
import Switch from '@mui/material/Switch'
import TextField from '@mui/material/TextField'
import { formatCost } from '../format.js'

// Spans both grid columns, for fields with a long helper text.
const FULL_WIDTH = { gridColumn: '1 / -1' }
// MUI treats the value '' as "nothing chosen" and hides it; these show "None" with the label above the box.
const SHOW_NONE = { select: { displayEmpty: true }, inputLabel: { shrink: true } }
const TRAFFIC_HELP =
  "This model's share of the endpoint's traffic. A new endpoint needs 100. " +
  'Models left at 0% stay deployed and are still billed.'

// A select box; choices are [{ value, label }].
function SelectField({ name, label, choices, form, onChange, helper, disabled, slotProps }) {
  return (
    <TextField
      select
      size="small"
      label={label}
      helperText={helper}
      disabled={disabled}
      slotProps={slotProps}
      value={form[name]}
      onChange={(event) => onChange(name, event.target.value)}
    >
      {choices.map((choice) => (
        <MenuItem key={choice.value} value={choice.value}>
          {choice.label}
        </MenuItem>
      ))}
    </TextField>
  )
}

// A text box (type "number" for counts and percentages).
function InputField({ name, label, form, onChange, helper, type, disabled, sx }) {
  return (
    <TextField
      size="small"
      type={type}
      label={label}
      helperText={helper}
      disabled={disabled}
      sx={sx}
      value={form[name]}
      onChange={(event) => onChange(name, event.target.value)}
    />
  )
}

// The choices of every select, worked out from the options the backend sent.
function selectChoices(form, options) {
  const model = options.models.find((entry) => entry.model_name === form.model_name)
  return {
    models: options.models.map((entry) => ({
      value: entry.model_name,
      label: `${entry.model_name} - ${entry.display_name}`,
    })),
    // "2 (v2, default)": Vertex's version number, then its aliases.
    versions: (model ? model.versions : []).map((version) => ({
      value: version.version_id,
      label: `${version.version_id} (${version.version_aliases.join(', ')})`,
    })),
    regions: [{ value: options.region, label: options.region }],
    machines: options.machine_types.map((machine) => ({
      value: machine.name,
      label: `${machine.name} (${formatCost(machine.hourly_cost, options.currency)} per hour per replica)`,
    })),
    accelerators: [{ value: '', label: 'None' }].concat(
      options.accelerator_types.map((type) => ({ value: type, label: type })),
    ),
    counts: options.accelerator_counts.map((count) => ({ value: count, label: String(count) })),
  }
}

function DeploymentForm({ form, options, onChange, onSubmit, disabled }) {
  const choices = selectChoices(form, options)
  return (
    <Box sx={{ mb: 3 }}>
      {/* Two columns on wider screens, one column on small ones. */}
      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 2, mb: 2 }}>
        <SelectField form={form} onChange={onChange} name="model_name" label="Model" choices={choices.models} />
        <SelectField form={form} onChange={onChange} name="version_id" label="Version" choices={choices.versions} />
        <InputField
          form={form} onChange={onChange}
          name="endpoint_name"
          label="Endpoint Name"
          helper="A new name creates an endpoint; an existing name deploys into that endpoint"
        />
        <SelectField
          form={form} onChange={onChange}
          name="region"
          label="Region"
          choices={choices.regions}
          helper="A model can only be deployed in its own region"
        />
        <SelectField
          form={form}
          onChange={onChange}
          name="machine_type"
          label="Machine Type"
          choices={choices.machines}
        />
        <InputField form={form} onChange={onChange} name="min_replica_count" label="Min Replica Count" type="number" />
        <FormControlLabel
          label="Autoscaling"
          control={
            <Switch checked={form.autoscaling} onChange={(event) => onChange('autoscaling', event.target.checked)} />
          }
        />
        <InputField
          form={form} onChange={onChange}
          name="max_replica_count"
          label="Max Replica Count"
          type="number"
          disabled={!form.autoscaling}
        />
        {form.autoscaling && (
          <InputField
            form={form}
            onChange={onChange}
            name="target_cpu_utilization"
            label="Target CPU utilization %"
            type="number"
          />
        )}
        <SelectField
          form={form}
          onChange={onChange}
          name="accelerator_type"
          label="Accelerator Type"
          choices={choices.accelerators}
          slotProps={SHOW_NONE}
        />
        <SelectField
          form={form} onChange={onChange}
          name="accelerator_count"
          label="Accelerator Count"
          choices={choices.counts}
          disabled={form.accelerator_type === ''}
        />
        <InputField
          form={form} onChange={onChange}
          name="traffic_percentage"
          label="Traffic Split %"
          type="number"
          sx={FULL_WIDTH}
          helper={TRAFFIC_HELP}
        />
        <InputField
          form={form} onChange={onChange}
          name="service_account"
          label="Service Account"
          sx={FULL_WIDTH}
          helper="Empty = Vertex AI's default serving account"
        />
        <Box sx={FULL_WIDTH}>
          <FormControlLabel
            label="Log endpoint request response"
            control={
              <Checkbox
                checked={form.log_requests}
                onChange={(event) => onChange('log_requests', event.target.checked)}
              />
            }
          />
          <FormHelperText>
            Writes requests and responses to BigQuery dataset {options.logging_dataset}. Set when the endpoint is
            created.
          </FormHelperText>
        </Box>
      </Box>
      <Button variant="contained" onClick={onSubmit} disabled={disabled}>
        Deploy
      </Button>
    </Box>
  )
}

export default DeploymentForm
