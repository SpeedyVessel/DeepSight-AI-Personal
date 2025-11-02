// App.jsx

import { analyze } from './api'
import { useState } from 'react'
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
} from '@mui/material'

import ViewSidebarIcon from '@mui/icons-material/ViewSidebar'
import DownloadIcon from '@mui/icons-material/Download'

// --- Layout constants ---
const PANEL_WIDTH = 360
const EDGE_CUSHION = 12
const BUBBLE_MAX = { xs: '92%', md: '78%' }

// map backend keys -> pretty panel titles
const TITLE_MAP = {
  risk_posture: "Risk Posture",
  weather: "Weather",
  pirate_activity: "Pirate Activity",
  piracy: "Pirate Activity",
  vessel_risk: "Vessel Risk",
  traffic: "Traffic",
  ports: "Nearby Ports",
}

// --- MGRS helpers ---
const normalizeGrid = s => (s || '').replace(/\s+/g, ' ').trim().toUpperCase()

function isValidMGRS (raw) {
  const s = normalizeGrid(raw)

  // pattern 1: no space between easting/northing (concatenated digits)
  const mConcat = s.match(/^(\d{1,2})([C-HJ-NP-X])\s*([A-HJ-NP-Z]{2})\s*(\d{2,10})$/)
  if (mConcat) {
    const zone = parseInt(mConcat[1], 10)
    if (zone < 1 || zone > 60) return false
    const digits = mConcat[4]
    if (digits.length % 2 !== 0 || digits.length > 10) return false
    const half = digits.length / 2
    const e = digits.slice(0, half)
    const n = digits.slice(half)
    return /^\d+$/.test(e) && /^\d+$/.test(n)
  }

  // pattern 2: explicit easting + northing chunks
  const mSplit = s.match(/^(\d{1,2})([C-HJ-NP-X])\s*([A-HJ-NP-Z]{2})\s*(\d{1,5})\s+(\d{1,5})$/)
  if (mSplit) {
    const zone = parseInt(mSplit[1], 10)
    if (zone < 1 || zone > 60) return false
    const e = mSplit[4], n = mSplit[5]
    if (e.length !== n.length) return false
    if (e.length < 1 || e.length > 5) return false
    return /^\d+$/.test(e) && /^\d+$/.test(n)
  }

  return false
}

// Yup schema
const formSchema = Yup.object({
  grid: Yup.string()
    .transform(v => normalizeGrid(v))
    .required('Grid is required')
    .test('mgrs', 'Enter a valid MGRS (e.g., 32T KT 9876 5432)', v => !v || isValidMGRS(v)),
  query: Yup.string()
    .trim()
    .min(3, 'Please enter a meaningful question')
    .required('Question is required'),
})

// Theme
const theme = createTheme({
  palette: { mode: 'light', primary: { main: '#4f46e5' } },
  shape: { borderRadius: 16 },
  components: {
    MuiTextField: { defaultProps: { size: 'medium', fullWidth: true } },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          minHeight: 56,
          '& .MuiInputBase-input': { paddingTop: 10, paddingBottom: 10 }
        }
      }
    },
    MuiAutocomplete: {
      defaultProps: { fullWidth: true },
      styleOverrides: {
        inputRoot: { minHeight: 56, paddingTop: '0 !important', paddingBottom: '0 !important' }
      }
    }
  }
})

export default function App () {
  const [messages, setMessages] = useState([])              // chat bubbles
  const [sections, setSections] = useState(null)            // sidebar panel data from API
  const [currentGrid, setCurrentGrid] = useState('')        // currently selected grid (for header chip)
  const [sidebarOpen, setSidebarOpen] = useState(true)      // controls right sidebar open/closed

  // export dialog state
  const [exportOpen, setExportOpen] = useState(false)
  const [exportSelection, setExportSelection] = useState({
    chat: true,
    panels: {}
  })

  // recently used coords for autocomplete
  const recentCoords = ['32T KT 9876 5432', '36R XS 1111 2222', '18S UJ 2345 6789']

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />

      <Box
        sx={{
          minHeight: '100vh',
          display: 'grid',
          gridTemplateColumns: {
            xs: '1fr',
            md: sidebarOpen ? `minmax(0, 1fr) ${PANEL_WIDTH}px` : '1fr'
          },
          bgcolor: 'background.default',
          transition: 'grid-template-columns 200ms ease'
        }}
      >
        {/* LEFT COLUMN */}
        <Box sx={{ px: { xs: 2, sm: 3, md: 4 }, py: 2, position: 'relative', pr: sidebarOpen ? {md: 4} : {md : 10}, }}>
          <Box sx={{ mx: 'auto', width: '100%', maxWidth: 1400 }}>

            {/* Top header row (title + status + Export button) */}
            <Stack
              direction="row"
              justifyContent="space-between"
              alignItems="center"
              mb={2}
            >
              <Typography variant="h5" fontWeight={600}>
                DeepSight AI
              </Typography>

              <Stack direction="row" spacing={2} alignItems="center">
                <Typography variant="body2" color="text.secondary">
                  Prototype • Last updated just now
                </Typography>

                <Button
                  size="small"
                  variant="outlined"
                  startIcon={<DownloadIcon />}
                  onClick={() => {
                    // when opening export modal, pre-populate checkbox state
                    const panelMap = {}
                    if (sections) {
                      Object.keys(sections).forEach(k => {
                        panelMap[k] = true // default: include all panels
                      })
                    }
                    setExportSelection({
                      chat: true,       // default include AI responses
                      panels: panelMap, // which sidebar panels to include
                    })
                    setExportOpen(true)
                  }}
                >
                  Export
                </Button>
              </Stack>
            </Stack>

            {/* ====== FORM + CHAT AREA ====== */}
            <Formik
              initialValues={{ grid: '', query: '' }}
              validationSchema={formSchema}
              validateOnBlur
              validateOnChange
              onSubmit={async (values, helpers) => {
                const grid = normalizeGrid(values.grid)
                const query = values.query.trim()

                // push user message bubble immediately
                const userMSG = { role: 'user', text: query, grid, ts: Date.now() }
                setMessages(m => [...m, userMSG])

                // push temp "thinking..." AI bubble
                const tempId = `tmp-${Date.now()}`
                setMessages(m => [
                  ...m,
                  { role: 'ai', text: 'Thinking…', grid, ts: tempId }
                ])

                try {
                  // call backend
                  const data = await analyze({ grid, query })

                  // pick what the AI should say in chat
                  const replyText = data?.summary || 'No summary returned.'

                  // replace "Thinking..." bubble with real answer
                  setMessages(m =>
                    m.map(msg =>
                      msg.ts === tempId
                        ? { ...msg, ts: Date.now() + 1, text: replyText }
                        : msg
                    )
                  )

                  // update the sidebar sections
                  setSections(data?.sections ?? null)
                } catch (e) {
                  // append an error bubble
                  setMessages(m => [
                    ...m,
                    {
                      role: 'ai',
                      text: `Request failed: ${e.message || 'Network error.'}`,
                      ts: Date.now() + 1
                    }
                  ])
                } finally {
                  // reset just the query field after submit
                  helpers.setValues({ grid: values.grid, query: '' })
                  helpers.setTouched({ grid: false, query: false })
                  helpers.setErrors({})
                  helpers.setSubmitting(false)
                }
              }}
            >
              {({
                values,
                errors,
                touched,
                handleBlur,
                setFieldValue,
                handleSubmit,
                isValid,
                isSubmitting
              }) => (
                <Grid container direction="column" sx={{ minHeight: 0 }}>
                  {/* INPUT ROW (flex, non-squishy) */}
                  <Grid item>
                    <form onSubmit={handleSubmit}>
                      <Box
                        sx={{
                          p: 2,
                          bgcolor: 'background.paper',
                          boxShadow: 1,
                          borderRadius: 3,
                          mb: 3,
                          width: '100%',
                          display: 'flex',
                          flexDirection: { xs: 'column', md: 'row' },
                          gap: 2,
                          alignItems: 'stretch',
                        }}
                      >
                        {/* GRID COORDS */}
                        <Box sx={{ minWidth: 0, flex: { xs: '1 1 auto', md: '0 1 34%' } }}>
                          <Autocomplete
                            freeSolo
                            options={recentCoords}
                            inputValue={values.grid}
                            onInputChange={(_, v) => {
                              const up = (v || '').toUpperCase()
                              setFieldValue('grid', up)
                              setCurrentGrid(up)
                            }}
                            onChange={(_, v) => {
                              const up = (v || '').toUpperCase()
                              setFieldValue('grid', up)
                              setCurrentGrid(up)
                            }}
                            renderInput={params => (
                              <TextField
                                {...params}
                                name="grid"
                                label="MGRS Grid Coordinates"
                                onBlur={e => {
                                  const norm = normalizeGrid(e.target.value)
                                  setFieldValue('grid', norm, true)
                                  setCurrentGrid(norm)
                                  handleBlur(e)
                                }}
                                error={touched.grid && Boolean(errors.grid)}
                                helperText={
                                  touched.grid && errors.grid
                                    ? errors.grid
                                    : ' '
                                }
                              />
                            )}
                          />
                        </Box>

                        {/* QUERY */}
                        <Box sx={{ minWidth: 0, flex: { xs: '1 1 auto', md: '1 1 0%' } }}>
                          <TextField
                            name="query"
                            label="Ask about risk, traffic, nearby ports…"
                            value={values.query}
                            onChange={e => setFieldValue('query', e.target.value)}
                            onBlur={handleBlur}
                            error={touched.query && Boolean(errors.query)}
                            helperText={
                              touched.query && errors.query
                                ? errors.query
                                : ' '
                            }
                          />
                        </Box>

                        {/* SUBMIT BUTTON */}
                        <Box
                          sx={{
                            display: 'flex',
                            alignItems: 'stretch',
                            flex: '0 0 auto'
                          }}
                        >
                          <Button
                            type="submit"
                            variant="contained"
                            size="medium"
                            sx={{
                              px: 3,
                              width: { xs: '100%', md: 'auto' },
                              height: { md: 56 },
                              alignSelf: 'stretch',
                            }}
                            disabled={
                              !isValid ||
                              isSubmitting ||
                              !values.grid ||
                              !values.query
                            }
                          >
                            Submit
                          </Button>
                        </Box>
                      </Box>
                    </form>
                  </Grid>

                  {/* CHAT */}
                  <Grid item xs sx={{ minHeight: 0 }}>
                    <Box
                      sx={{
                        position: 'relative',
                        height: '100%',
                        overflow: 'auto',
                        pr: { xs: 0, md: EDGE_CUSHION },
                        pl: { xs: 0, md: EDGE_CUSHION },
                      }}
                    >
                      <Stack spacing={1.5} sx={{ py: 1 }}>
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
              backgroundColor: 'background.paper'
            }}
          >
            <SidebarPanels
              grid={currentGrid || null}
              sections={sections}
              onRequestClose={() => setSidebarOpen(false)} // <<— sidebar controls the toggle
            />
          </Box>
        )}
      </Box>

      {/* Reopen FAB when sidebar is closed (md+) */}
      {!sidebarOpen && (
        <Tooltip title="Show panels">
          <Fab
            color="primary"
            size="small"
            onClick={() => setSidebarOpen(true)}
            sx={{
              position: 'fixed',
              right: 12,
              top: 12,
              display: { xs: 'none', md: 'flex' },
              zIndex: (t) => t.zIndex.drawer + 1
            }}
            aria-label="Show panels"
          >
            <ViewSidebarIcon />
          </Fab>
        </Tooltip>
      )}

      {/* Export Dialog lives OUTSIDE main grid so it can float above everything */}
      <ExportDialog
        open={exportOpen}
        onClose={() => setExportOpen(false)}
        sections={sections}
        messages={messages}
        exportSelection={exportSelection}
        setExportSelection={setExportSelection}
      />
    </ThemeProvider>
  )
}

/* Chat bubble component */
function MessageBubble ({ role, text }) {
  const isUser = role === 'user'

  return (
    <Paper
      elevation={1}
      sx={{
        alignSelf: isUser ? 'flex-end' : 'flex-start',
        marginRight: isUser ? `${EDGE_CUSHION}px` : 0,
        marginLeft: !isUser ? `${EDGE_CUSHION}px` : 0,
        bgcolor: isUser ? 'primary.main' : 'background.paper',
        color: isUser ? 'primary.contrastText' : 'text.primary',
        px: 2,
        py: 1.5,
        width: 'fit-content',
        maxWidth: BUBBLE_MAX,
        borderRadius: 3
      }}
    >
      <Typography variant="body2" whiteSpace="pre-line">
        {text}
      </Typography>
    </Paper>
  )
}

/* Export dialog component */
function ExportDialog({
  open,
  onClose,
  sections,
  messages,
  exportSelection,
  setExportSelection,
}) {
  // builds final JSON and triggers browser download
  const handleDownload = () => {
    // 1. collect selected sidebar panel data
    const selectedPanelsData = {}
    if (sections && exportSelection.panels) {
      for (const [key, shouldInclude] of Object.entries(exportSelection.panels)) {
        if (shouldInclude && sections[key]) {
          selectedPanelsData[key] = sections[key]
        }
      }
    }

    // 2. collect AI responses from chat (not user messages)
    let aiMessages = []
    if (exportSelection.chat && Array.isArray(messages)) {
      aiMessages = messages
        .filter(m => m.role === 'ai')
        .map(m => ({
          text: m.text,
          ts: m.ts,
        }))
    }

    // 3. build payload
    const payload = {
      exported_at: new Date().toISOString(),
      panels: selectedPanelsData,
      ai_responses: aiMessages,
    }

    // 4. create a JSON blob + trigger download
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: 'application/json',
    })

    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'deepsight_export.json' // filename for download
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)

    onClose()
  }

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Export Data</DialogTitle>
      <DialogContent dividers sx={{ pt: 2 }}>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Choose what you want in the JSON export.
        </Typography>

        {/* Panels section */}
        <FormGroup sx={{ mb: 2 }}>
          <Typography variant="subtitle2" sx={{ mb: 1 }}>
            Panels
          </Typography>

          {sections
            ? Object.keys(sections).map(key => (
                <FormControlLabel
                  key={key}
                  control={
                    <Checkbox
                      checked={!!exportSelection.panels?.[key]}
                      onChange={e => {
                        const checked = e.target.checked
                        setExportSelection(sel => ({
                          ...sel,
                          panels: {
                            ...sel.panels,
                            [key]: checked,
                          },
                        }))
                      }}
                    />
                  }
                  // Use TITLE_MAP name if possible, fallback to the raw key
                  label={TITLE_MAP[key] || key}
                />
              ))
            : (
              <Typography
                variant="body2"
                color="text.secondary"
                sx={{ fontStyle: 'italic', ml: 1 }}
              >
                No panels available.
              </Typography>
            )
          }
        </FormGroup>

        {/* Chat export toggle */}
        <FormGroup>
          <Typography variant="subtitle2" sx={{ mb: 1 }}>
            Conversation
          </Typography>

          <FormControlLabel
            control={
              <Checkbox
                checked={exportSelection.chat}
                onChange={e => {
                  const checked = e.target.checked
                  setExportSelection(sel => ({
                    ...sel,
                    chat: checked,
                  }))
                }}
              />
            }
            label="Include AI responses"
          />
        </FormGroup>
      </DialogContent>

      <DialogActions>
        <Button onClick={onClose} color="inherit">
          Cancel
        </Button>
        <Button variant="contained" onClick={handleDownload}>
          Download JSON
        </Button>
      </DialogActions>
    </Dialog>
  )
}
