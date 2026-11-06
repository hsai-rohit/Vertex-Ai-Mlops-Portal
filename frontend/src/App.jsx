import { useEffect, useState } from 'react'
import AppBar from '@mui/material/AppBar'
import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import Drawer from '@mui/material/Drawer'
import List from '@mui/material/List'
import ListItemButton from '@mui/material/ListItemButton'
import ListItemText from '@mui/material/ListItemText'
import Toolbar from '@mui/material/Toolbar'
import Typography from '@mui/material/Typography'
import { getHealth } from './api.js'
import PipelineDashboard from './sections/PipelineDashboard.jsx'
import CostAnalysis from './sections/CostAnalysis.jsx'
import LogViewer from './sections/LogViewer.jsx'
import ModelRegistry from './sections/ModelRegistry.jsx'
import ModelDeployment from './sections/ModelDeployment.jsx'
import EndpointManagement from './sections/EndpointManagement.jsx'

const DRAWER_WIDTH = 240

// One entry per PRD module. The menu and the main area are both built from this list.
const SECTIONS = [
  { key: 'pipelines', label: 'Pipeline Dashboard', component: PipelineDashboard },
  { key: 'costs', label: 'Cost Analysis', component: CostAnalysis },
  { key: 'logs', label: 'Log Viewer', component: LogViewer },
  { key: 'models', label: 'Model Registry', component: ModelRegistry },
  { key: 'deployment', label: 'Model Deployment', component: ModelDeployment },
  { key: 'endpoints', label: 'Endpoint Management', component: EndpointManagement },
]

// Text on the right of the top bar: project info, or an error if the backend is down.
function getStatusText(health, healthError) {
  if (healthError) return 'Backend not reachable'
  if (!health) return 'Connecting...'
  return `Project: ${health.project_id} | Region: ${health.region}`
}

function TopBar({ statusText, isMock }) {
  return (
    // zIndex puts the bar above the drawer, so the drawer starts below it.
    <AppBar position="fixed" sx={{ zIndex: (theme) => theme.zIndex.drawer + 1 }}>
      <Toolbar>
        <Typography variant="h6" sx={{ flexGrow: 1 }}>
          MLOps Portal
        </Typography>
        {/* Shown whenever the backend runs on mock_data.json, so sample numbers are never taken for real ones. */}
        {isMock && <Chip label="MOCK DATA" color="warning" size="small" sx={{ mr: 2, fontWeight: 'bold' }} />}
        <Typography variant="body2">{statusText}</Typography>
      </Toolbar>
    </AppBar>
  )
}

function SideMenu({ selectedSection, onSelect }) {
  return (
    <Drawer
      variant="permanent"
      sx={{ width: DRAWER_WIDTH, '& .MuiDrawer-paper': { width: DRAWER_WIDTH } }}
    >
      {/* Empty Toolbar = a spacer the same height as the top bar */}
      <Toolbar />
      <List>
        {SECTIONS.map((section) => (
          <ListItemButton
            key={section.key}
            selected={section.key === selectedSection}
            onClick={() => onSelect(section.key)}
          >
            <ListItemText primary={section.label} />
          </ListItemButton>
        ))}
      </List>
    </Drawer>
  )
}

function App() {
  const [selectedSection, setSelectedSection] = useState('pipelines')
  const [health, setHealth] = useState(null)
  const [healthError, setHealthError] = useState(false)

  // Ask the backend for project info once, when the page first loads.
  useEffect(() => {
    getHealth()
      .then((data) => setHealth(data))
      .catch(() => setHealthError(true))
  }, [])

  const CurrentSection = SECTIONS.find((s) => s.key === selectedSection).component

  return (
    <Box sx={{ display: 'flex' }}>
      <TopBar statusText={getStatusText(health, healthError)} isMock={health !== null && health.use_mock_data} />
      <SideMenu selectedSection={selectedSection} onSelect={setSelectedSection} />
      {/* minWidth 0: flex items don't shrink below their content without it,
          so only a wide table scrolls sideways, not the whole page */}
      <Box component="main" sx={{ flexGrow: 1, p: 3, minWidth: 0 }}>
        <Toolbar />
        <CurrentSection />
      </Box>
    </Box>
  )
}

export default App
