import { analyze } from './api'
import { useState, useEffect } from 'react'
import { Formik } from 'formik'
import * as Yup from 'yup'
import SidebarPanels from './SidebarPanels.jsx'

import {
  ThemeProvider,
  createTheme,
  CssBaseline,
  Grid,
  Stack,
  Button,
  Paper,
  Typography,
  TextField,
  Autocomplete,
  Box,
  Tooltip,
  Fab,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  FormGroup,
  FormControlLabel,
  Checkbox,
  Divider,
  Badge,
} from '@mui/material'

import ViewSidebarIcon from '@mui/icons-material/ViewSidebar'
import DownloadIcon from '@mui/icons-material/Download'

// --- Layout constants ---
const PANEL_WIDTH = 360
const EDGE_CUSHION = 12
const BUBBLE_MAX = { xs: '92%', md: '78%' }

// --- MGRS helpers ---
const normalizeGrid = s => (s || '').replace(/\s+/g, ' ').trim().toUpperCase()

function isValidMGRS(raw) {
  const s = normalizeGrid(raw)
  const mConcat = s.match(/^(\d{1,2})([C-HJ-NP-X])\s*([A-HJ-NP-Z]{2})\s*(\d{2,10})$/)
  if (mConcat) {
    const digits = mConcat[4]
    return digits.length % 2 === 0 && digits.length <= 10
  }
  const mSplit = s.match(/^(\d{1,2})([C-HJ-NP-X])\s*([A-HJ-NP-Z]{2})\s*(\d{1,5})\s+(\d{1,5})$/)
  if (mSplit) return mSplit[4].length === mSplit[5].length
  return false
}

// Yup schema
const formSchema = Yup.object({
  grid: Yup.string()
    .transform(v => normalizeGrid(v))
    .required('Grid is required')
    .test('mgrs', 'Enter a valid MGRS', v => !v || isValidMGRS(v)),
  query: Yup.string()
    .trim()
    .min(3)
    .required('Question is required'),
})

// Theme
const theme = createTheme({
  palette: { mode: 'light', primary: { main: '#4f46e5' } },
  shape: { borderRadius: 16 },
})

// ---------------------------------------------------------
//                  EXPORT DIALOG
// ---------------------------------------------------------
function ExportDialog({
  open,
  onClose,
  exportSelection,
  setExportSelection,
  sections,
  messages,
  currentGrid,
}) {
  if (!open) return null

  function handleDownload() {
    const pickedPanels = {}
    if (sections && exportSelection?.panels) {
      for (const [panelKey, include] of Object.entries(exportSelection.panels)) {
        if (include && sections[panelKey]) pickedPanels[panelKey] = sections[panelKey]
      }
    }

    let convo = []
    if (exportSelection.chat) {
      convo = messages
        .filter(m => m.role === 'ai')
        .map(m => ({ role: 'ai', text: m.text, ts: m.ts }))
    }

    const payload = {
      grid: currentGrid || null,
      exported_at: new Date().toISOString(),
      panels: pickedPanels,
      ai_summaries: convo,
    }

    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `deepsight_export_${Date.now()}.json`
    a.click()
    URL.revokeObjectURL(url)
    onClose()
  }

  const panelKeys = sections ? Object.keys(sections) : []

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Export Report</DialogTitle>
      <DialogContent dividers>
        <FormGroup sx={{ mb: 2 }}>
          <FormControlLabel
            control={
              <Checkbox
                checked={!!exportSelection.chat}
                onChange={() =>
                  setExportSelection(sel => ({ ...sel, chat: !sel.chat }))
                }
              />
            }
            label="Include AI chat"
          />
        </FormGroup>

        <Divider sx={{ my: 2 }} />

        <Typography variant="subtitle2">Sidebar Panels</Typography>

        <FormGroup>
          {panelKeys.length === 0 && (
            <Typography variant="body2" color="text.secondary">(No sidebar data yet)</Typography>
          )}
          {panelKeys.map(key => (
            <FormControlLabel
              key={key}
              control={
                <Checkbox
                  checked={!!exportSelection.panels?.[key]}
                  onChange={() =>
                    setExportSelection(sel => ({
                      ...sel,
                      panels: {
                        ...sel.panels,
                        [key]: !sel.panels[key],
                      },
                    }))
                  }
                />
              }
              label={key}
            />
          ))}
        </FormGroup>
      </DialogContent>

      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button
          variant="contained"
          onClick={handleDownload}
          disabled={
            !exportSelection.chat &&
            !Object.values(exportSelection.panels || {}).some(Boolean)
          }
        >
          Download JSON
        </Button>
      </DialogActions>
    </Dialog>
  )
}

// ---------------------------------------------------------
//                     MAIN APP
// ---------------------------------------------------------
export default function App() {
  const [messages, setMessages] = useState([])
  const [sections, setSections] = useState(null)
  const [currentGrid, setCurrentGrid] = useState('')
  const [sidebarOpen, setSidebarOpen] = useState(true)

  const [recentGrids, setRecentGrids] = useState([])
  const [lastUpdatedTs, setLastUpdatedTs] = useState(null)

  const [exportOpen, setExportOpen] = useState(false)
  const [exportSelection, setExportSelection] = useState({
    chat: true,
    panels: {},
  })

  const [panelUnread, setPanelUnread] = useState({})

  // ---------------------------------------------------------
  //              APPLY NEW SECTIONS
  // ---------------------------------------------------------
  function applyNewSections(newSections) {
    setSections(prev => {
      setPanelUnread(prevUnread => {
        const next = { ...prevUnread }
        for (const key of Object.keys(newSections || {})) {
          const changed =
            JSON.stringify(prev?.[key]?.data) !==
            JSON.stringify(newSections?.[key]?.data)
          if (changed) next[key] = true
        }
        return next
      })
      return newSections
    })
    if (newSections && Object.keys(newSections).length > 0) {
      setLastUpdatedTs(Date.now())
    }
  }

  // ---------------------------------------------------------
  //                POLLING HOOK
  // ---------------------------------------------------------
  useEffect(() => {
    if (!currentGrid) return

    const norm = currentGrid.trim().toUpperCase()
    if (!norm) return

    const interval = setInterval(async () => {
      try {
        const res = await fetch(`/grid/${norm}/sections`)
        if (!res.ok) return
        const data = await res.json()
        if (data && Object.keys(data).length > 0) {
          applyNewSections(data)
        }
      } catch (err) {
        console.error("poll error:", err)
      }
    }, 4000)

    return () => clearInterval(interval)
  }, [currentGrid])

  // ---------------------------------------------------------
  //                      RENDER
  // ---------------------------------------------------------
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />

      <Box
        sx={{
          minHeight: '100vh',
          display: 'grid',
          gridTemplateColumns: {
            xs: '1fr',
            md: sidebarOpen ? `minmax(0, 1fr) ${PANEL_WIDTH}px` : '1fr',
          },
          transition: 'grid-template-columns 200ms ease',
        }}
      >

        {/* LEFT COLUMN */}
        <Box sx={{ px: 4, py: 2 }}>
          <Box sx={{ width: '100%', maxWidth: 1400, mx: 'auto' }}>

            {/* HEADER */}
            <Stack direction="row" justifyContent="space-between" alignItems="center" mb={2}>
              <Typography variant="h5" fontWeight={600}>DeepSight AI</Typography>

              <Stack direction="row" spacing={2} alignItems="center">
                <Typography variant="body2" color="text.secondary">
                  {lastUpdatedTs
                    ? `Last updated ${new Date(lastUpdatedTs).toLocaleString()}`
                    : 'No data yet'}
                </Typography>

                <Button
                  variant="outlined"
                  size="small"
                  onClick={() => {
                    const panelMap = {}
                    if (sections) {
                      Object.keys(sections).forEach(k => {
                        panelMap[k] = true
                      })
                    }
                    setExportSelection({ chat: true, panels: panelMap })
                    setExportOpen(true)
                  }}
                >
                  <DownloadIcon sx={{ mr: 1 }} fontSize="small" /> Export
                </Button>
              </Stack>
            </Stack>

            {/* ------------------------ */}
            {/* FORMIK FORM */}
            {/* ------------------------ */}
            <Formik
              initialValues={{ grid: '', query: '' }}
              validationSchema={formSchema}
              onSubmit={async (values, helpers) => {
                const grid = normalizeGrid(values.grid)
                const query = values.query.trim()

                const userMSG = { role: 'user', text: query, grid, ts: Date.now() }
                setMessages(m => [...m, userMSG])

                const tempId = `tmp-${Date.now()}`
                setMessages(m => [...m, { role: 'ai', text: "Thinking…", ts: tempId }])

                try {
                  const data = await analyze({ grid, query })
                  setMessages(m =>
                    m.map(msg =>
                      msg.ts === tempId ? { ...msg, ts: Date.now(), text: data.summary } : msg
                    )
                  )
                  setCurrentGrid(grid)
                  setRecentGrids(prev => [grid, ...prev.filter(g => g !== grid)])
                } catch (e) {
                  setMessages(m => [...m, { role: 'ai', text: `Error: ${e.message}`, ts: Date.now() }])
                } finally {
                  helpers.setValues({ grid: values.grid, query: '' })
                }
              }}
            >
              {({
                values,
                errors,
                touched,
                setFieldValue,
                handleBlur,
                handleSubmit,
                isValid,
                isSubmitting,
              }) => (
                <Grid container direction="column">
                  <Grid item>
                    <form onSubmit={handleSubmit}>
                      <Box
                        sx={{
                          p: 2,
                          mb: 3,
                          bgcolor: 'background.paper',
                          borderRadius: 3,
                          display: 'flex',
                          gap: 2,
                          flexDirection: { xs: 'column', md: 'row' },
                        }}
                      >
                        {/* GRID INPUT */}
                        <Box sx={{ flex: { xs: '1', md: '0 1 34%' } }}>
                          <Autocomplete
                            freeSolo
                            options={recentGrids}
                            inputValue={values.grid}
                            onInputChange={(_, v) => {
                              const up = v.toUpperCase()
                              setFieldValue('grid', up)
                              setCurrentGrid(up)
                            }}
                            renderInput={params => (
                              <TextField
                                {...params}
                                name="grid"
                                label="MGRS Grid Coordinates"
                                error={touched.grid && Boolean(errors.grid)}
                                helperText={touched.grid && errors.grid ? errors.grid : ' '}
                                onBlur={e => {
                                  const norm = normalizeGrid(e.target.value)
                                  setFieldValue('grid', norm, true)
                                  setCurrentGrid(norm)
                                }}
                              />
                            )}
                          />
                        </Box>

                        {/* QUERY */}
                        <Box sx={{ flex: '1' }}>
                          <TextField
                            name="query"
                            label="Ask about risk, traffic, ports…"
                            value={values.query}
                            onChange={e => setFieldValue('query', e.target.value)}
                            onBlur={handleBlur}
                            error={touched.query && Boolean(errors.query)}
                            helperText={touched.query && errors.query ? errors.query : ' '}
                          />
                        </Box>

                        {/* SUBMIT */}
                        <Box sx={{ flex: '0 0 auto' }}>
                          <Button
                            type="submit"
                            variant="contained"
                            disabled={!isValid || isSubmitting || !values.grid || !values.query}
                            sx={{ height: 56, px: 3 }}
                          >
                            Submit
                          </Button>
                        </Box>
                      </Box>
                    </form>
                  </Grid>

                  {/* CHAT */}
                  <Grid item xs>
                    <Box sx={{ height: '100%', overflow: 'auto', p: 1 }}>
                      <Stack spacing={1.5}>
                        {messages.map((m, i) => (
                          <MessageBubble key={i} role={m.role} text={m.text} />
                        ))}
                      </Stack>
                    </Box>
                  </Grid>
                </Grid>
              )}
            </Formik>
          </Box>
        </Box>

        {/* RIGHT SIDEBAR */}
        {sidebarOpen && (
          <Box
            sx={{
              display: { xs: 'none', md: 'block' },
              borderLeft: 1,
              borderColor: 'divider',
              height: '100vh',
              position: 'sticky',
              top: 0,
              bgcolor: 'background.paper',
            }}
          >
            <SidebarPanels
              grid={currentGrid}
              sections={sections}
              panelUnread={panelUnread}
              onPanelViewed={panelKey =>
                setPanelUnread(prev => ({ ...prev, [panelKey]: false }))
              }
              onRequestClose={() => setSidebarOpen(false)}
            />
          </Box>
        )}
      </Box>

      {/* FAB reopen */}
      {!sidebarOpen && (
        <Tooltip title="Show panels">
          <Fab
            color="primary"
            size="small"
            onClick={() => setSidebarOpen(true)}
            sx={{
              position: 'fixed',
              top: 12,
              right: 12,
              display: { xs: 'none', md: 'flex' },
            }}
          >
            <Badge
              color="warning"
              badgeContent={
                Object.values(panelUnread || {}).filter(Boolean).length || null
              }
            >
              <ViewSidebarIcon />
            </Badge>
          </Fab>
        </Tooltip>
      )}

      {/* EXPORT */}
      <ExportDialog
        open={exportOpen}
        onClose={() => setExportOpen(false)}
        exportSelection={exportSelection}
        setExportSelection={setExportSelection}
        sections={sections}
        messages={messages}
        currentGrid={currentGrid}
      />
    </ThemeProvider>
  )
}

// ---------------------------------------------------------
//           MESSAGE BUBBLE COMPONENT
// ---------------------------------------------------------
function MessageBubble({ role, text }) {
  const isUser = role === 'user'
  return (
    <Paper
      sx={{
        alignSelf: isUser ? 'flex-end' : 'flex-start',
        bgcolor: isUser ? 'primary.main' : 'background.paper',
        color: isUser ? 'primary.contrastText' : 'text.primary',
        px: 2,
        py: 1.5,
        borderRadius: 3,
        maxWidth: BUBBLE_MAX,
      }}
    >
      <Typography variant="body2">{text}</Typography>
    </Paper>
  )
}
