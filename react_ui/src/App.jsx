import { analyze } from './api'
import { getGridSections } from './api';
import { useState, useEffect } from 'react'
import { Formik } from 'formik'
import * as Yup from 'yup'
import * as mgrs from 'mgrs'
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

function parseMGRSParts(raw) {
  const s = normalizeGrid(raw)

  // Style: 32T KT 9876 5432  or  32TKT98765432
  const mConcat = s.match(/^(\d{1,2})([C-HJ-NP-X])\s*([A-HJ-NP-Z]{2})\s*(\d{2,10})$/)
  if (mConcat) {
    const zone = parseInt(mConcat[1], 10)
    if (zone < 1 || zone > 60) return null

    const band = mConcat[2]
    const square = mConcat[3]
    const digits = mConcat[4]

    // total digits must be even and ≤ 10 (so 1–5 per e/n)
    if (digits.length % 2 !== 0 || digits.length > 10) return null

    const half = digits.length / 2
    const e = digits.slice(0, half)
    const n = digits.slice(half)

    return {
      zone,
      band,
      square,
      e,
      n,
      precision: e.length,
      normalized: `${zone}${band}${square}${e}${n}`,
    }
  }

  // Style: 32T KT 9876 5432 (split e/n)
  const mSplit = s.match(/^(\d{1,2})([C-HJ-NP-X])\s*([A-HJ-NP-Z]{2})\s*(\d{1,5})\s+(\d{1,5})$/)
  if (mSplit) {
    const zone = parseInt(mSplit[1], 10)
    if (zone < 1 || zone > 60) return null

    const band = mSplit[2]
    const square = mSplit[3]
    const e = mSplit[4]
    const n = mSplit[5]

    // must be equal length and 1–5 digits
    if (e.length !== n.length) return null
    if (e.length < 1 || e.length > 5) return null

    return {
      zone,
      band,
      square,
      e,
      n,
      precision: e.length,
      normalized: `${zone}${band}${square}${e}${n}`,
    }
  }

  return null
}

function isValidMGRS(raw) {
  try {
    const parsed = parseMGRSParts(raw)
    if (!parsed) return false

    const { normalized, precision } = parsed

    // 1) Can we convert to lat/lon at all?
    const [lon, lat] = mgrs.toPoint(normalized)

    if (!Number.isFinite(lat) || !Number.isFinite(lon)) return false

    //  MGRS typically covers approx -80 to +84 lat
    if (lat < -80 || lat > 84) return false

    // 2) Round-trip check: lat/lon → MGRS with same precision
    const roundTripped = mgrs.forward([lon, lat], precision)

    // normalize both forms
    const normIn = normalized.toUpperCase()
    const normOut = roundTripped.replace(/\s+/g, '').toUpperCase()

    return normIn === normOut
  } catch (err) {
    console.error('isValidMGRS error for input:', raw, err)
    return false
  }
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

// Thinking messages 
const THINKING_VARIANTS = [
  'Analyzing your grid…',
  'Fetching latest maritime intel…',
  'Cross-checking nearby incidents…',
  'Summarizing your local risk picture…',
  'Making sure the AI doesn’t hallucinate an island…',
]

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

/**
 * ---------------------------
 * Export Dialog Component
 * lets the user choose which panels + chat to include in the JSON export
 * ---------------------------
 */
function ExportDialog ({
  open,
  onClose,
  exportSelection,
  setExportSelection,
  sections,
  messages,
  currentGrid,
}) {
  if (!open) return null

  // Build the JSON payload the user will download
  function handleDownload () {
    // Filter which panels they actually asked to include
    const pickedPanels = {}
    if (sections && exportSelection?.panels) {
      for (const [panelKey, include] of Object.entries(exportSelection.panels)) {
        if (include && sections[panelKey]) {
          pickedPanels[panelKey] = sections[panelKey]
        }
      }
    }

    // Filter AI chat responses only if chat is checked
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

    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: 'application/json'
    })
    const url = URL.createObjectURL(blob)

    const a = document.createElement('a')
    a.href = url
    a.download = `deepsight_export_${Date.now()}.json`
    a.click()
    URL.revokeObjectURL(url)

    onClose()
  }

  // helper to toggle chat checkbox
  function toggleChat () {
    setExportSelection(sel => ({
      ...sel,
      chat: !sel.chat
    }))
  }

  // helper to toggle individual panel checkbox
  function togglePanel (panelKey) {
    setExportSelection(sel => ({
      ...sel,
      panels: {
        ...sel.panels,
        [panelKey]: !sel.panels[panelKey]
      }
    }))
  }

  const panelKeys = sections ? Object.keys(sections) : []

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Export Report</DialogTitle>
      <DialogContent dividers>
        <Typography variant="body2" sx={{ mb: 2 }}>
          Choose what to include in the exported JSON file.
        </Typography>

        <FormGroup sx={{ mb: 2 }}>
          <FormControlLabel
            control={
              <Checkbox
                checked={!!exportSelection.chat}
                onChange={toggleChat}
              />
            }
            label="Include AI responses from the chat"
          />
        </FormGroup>

        <Divider sx={{ my: 2 }} />

        <Typography variant="subtitle2" sx={{ mb: 1 }}>
          Sidebar Intelligence Panels
        </Typography>

        <FormGroup>
          {panelKeys.length === 0 && (
            <Typography variant="body2" color="text.secondary">
              (No sidebar data yet)
            </Typography>
          )}

          {panelKeys.map(key => (
            <FormControlLabel
              key={key}
              control={
                <Checkbox
                  checked={!!exportSelection.panels?.[key]}
                  onChange={() => togglePanel(key)}
                />
              }
              label={key}
            />
          ))}
        </FormGroup>
      </DialogContent>

      <DialogActions>
        <Button onClick={onClose} color="inherit">Cancel</Button>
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

export default function App () {
  // -----------------------------
  // Chat + sidebar data state
  // -----------------------------
  const [messages, setMessages] = useState([])
  const [sections, setSections] = useState({})
  const [currentGrid, setCurrentGrid] = useState('')
  const [sidebarOpen, setSidebarOpen] = useState(true)

  //  dynamic "recent grids" list for the Autocomplete options
  const [recentGrids, setRecentGrids] = useState([])

  // timestamp of when sidebar data was last updated
  const [lastUpdatedTs, setLastUpdatedTs] = useState(null)

  // export dialog state
  const [exportOpen, setExportOpen] = useState(false)
  const [exportSelection, setExportSelection] = useState({
    chat: true,
    panels: {}, // { weather: true, risk_posture: false, ... }
  })

  // track unread updates per panel.
  // shape: { weather: true, piracy: false, ... }
  const [panelUnread, setPanelUnread] = useState({})

// Thinking messages 
const [thinkingId, setThinkingId] = useState(null)
const [thinkingIndex, setThinkingIndex] = useState(0)


  /**
   * applyNewSections(newSections)
   * - updates the sidebar panels
   * - records lastUpdatedTs
   * - figures out which panels changed and tags them as "unread"
   */
  function applyNewSections (newSections) {
    setSections(prevSections => {
      // figure out unread panels based on changed data
      setPanelUnread(prevUnread => {
        const nextUnread = { ...prevUnread }

        for (const key of Object.keys(newSections || {})) {
          const prevData = prevSections?.[key]?.data
          const nextData = newSections?.[key]?.data

          // basic diff check
          const changed = JSON.stringify(prevData) !== JSON.stringify(nextData)
          if (changed) {
            nextUnread[key] = true
          }
        }

        return nextUnread
      })

      return newSections || null
    })

    if (newSections && Object.keys(newSections).length > 0) {
      setLastUpdatedTs(Date.now())
    }
  }

  // ---------------------------------------------------------
  //          SIMPLE POLLING (every 4 seconds)
  // ---------------------------------------------------------
  useEffect(() => {
  if (!currentGrid) return;

  const interval = setInterval(async () => {
    try {
      const sidebarSections = await getGridSections(currentGrid.trim().toUpperCase());
      console.log("Sidebar panels fetched:", sidebarSections);
      if (sidebarSections && Object.keys(sidebarSections).length > 0) {
        applyNewSections(sidebarSections);
      }
    } catch (e) {
      console.error("Sidebar fetch error:", e);
    }
  }, 4000);

  return () => clearInterval(interval);
}, [currentGrid]);

 // ---------------------------------------------------------
  //          Thinking Message Rotation (every 2.5 seconds)
  // ---------------------------------------------------------
  useEffect(() => {
  if (!thinkingId) return

  // reset index when a new request starts
  setThinkingIndex(0)

  const interval = setInterval(() => {
    setThinkingIndex(prevIndex => {
      const nextIndex = (prevIndex + 1) % THINKING_VARIANTS.length

      setMessages(prevMsgs =>
        prevMsgs.map(m =>
          m.ts === thinkingId
            ? { ...m, text: THINKING_VARIANTS[nextIndex] }
            : m
        )
      )

      return nextIndex
    })
  }, 2500) // rotate every 2.5 seconds (tweak as you like)

  return () => clearInterval(interval)
}, [thinkingId, setMessages])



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
        <Box sx={{ px: { xs: 2, sm: 3, md: 4 }, py: 2, position: 'relative' }}>
          <Box sx={{ mx: 'auto', width: '100%', maxWidth: 1400 }}>
            {/* Header row */}
            <Stack
              direction="row"
              justifyContent="space-between"
              alignItems="center"
              mb={2}
              // give the right side some padding so it doesn't collide with the reopen FAB
              sx={{ pr: { xs: 0, md: '64px' } }}
            >
              <Typography variant="h5" fontWeight={600}>DeepSight AI</Typography>

              <Stack direction="row" spacing={2} alignItems="center">
                {/* "Last updated" is now real time, not hardcoded */}
                <Typography variant="body2" color="text.secondary">
                  {/*lastUpdatedTs
                    ? `Last updated ${new Date(lastUpdatedTs).toLocaleString()}`
                    : 'No data yet'*/}
                </Typography>

                {/* Export button */}
                <Button
                  size="small"
                  variant="outlined"
                  onClick={() => {
                    // when opening, build default checkbox map from current sections
                    const panelMap = {}
                    if (sections) {
                      Object.keys(sections).forEach(k => {
                        panelMap[k] = true // default panels checked on open
                      })
                    }
                    setExportSelection({
                      chat: true,
                      panels: panelMap
                    })
                    setExportOpen(true)
                  }}
                >
                  <DownloadIcon fontSize="small" sx={{ mr: 1 }} />
                  Export
                </Button>
              </Stack>
            </Stack>

            {/* ------------------------- */}
            {/* FORMIK FORM / INPUT AREA  */}
            {/* ------------------------- */}
            <Formik
              initialValues={{ grid: '', query: '' }}
              validationSchema={formSchema}
              validateOnBlur
              validateOnChange
              onSubmit={async (values, helpers) => {
                const grid = normalizeGrid(values.grid)
                const query = values.query.trim()

                // user sends prompt -> add user bubble
                const userMSG = { role: 'user', text: query, grid, ts: Date.now() }
                setMessages(m => [...m, userMSG])

                // temp "Thinking..." response bubble
                const tempId = `tmp-${Date.now()}`
                setMessages(m => [
                  ...m,
                  { role: 'ai', text: 'Thinking…', grid, ts: tempId }
                ])

                setThinkingId(tempId)   // start rotating this bubble

                try {
                  // REAL PIPELINE CALL (uncomment later when backend is alive)
                  const data = await analyze({ grid, query })

                  // replace "Thinking…" bubble with actual answer
                  const replyText = data?.summary || 'No summary returned.'
                  setMessages(m =>
                    m.map(msg =>
                      msg.ts === tempId
                        ? { ...msg, ts: Date.now() + 1, text: replyText }
                        : msg
                    )
                  )

                  // push panel info into the sidebar (and set unread flags)
                  applyNewSections(data?.sections ?? null)

                  // show grid chip label in sidebar header
                  setCurrentGrid(grid)

                  // update recent grids (for the dropdown)
                  setRecentGrids(prev => {
                    const norm = grid
                    const withoutDupes = prev.filter(g => g !== norm)
                    return [norm, ...withoutDupes].slice(0, 5)
                  })
                } catch (e) {
                  setMessages(m => [
                    ...m,
                    {
                      role: 'ai',
                      text: `Request failed: ${e.message || 'Network error.'}`,
                      ts: Date.now() + 1
                    }
                  ])
                } finally {
                  // Reset just the query box, keep the grid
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
                          alignItems: 'stretch'
                        }}
                      >
                        {/* GRID COORDS */}
                        <Box
                          sx={{
                            minWidth: 0,
                            flex: { xs: '1 1 auto', md: '0 1 34%' }
                          }}
                        >
                          <Autocomplete
                            freeSolo
                            // recentGrids comes from live state, not a hardcoded list
                            options={recentGrids}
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
                                name='grid'
                                label='MGRS Grid Coordinates'
                                onBlur={e => {
                                  const norm = normalizeGrid(e.target.value)
                                  setFieldValue('grid', norm, true)
                                  setCurrentGrid(norm)
                                  handleBlur(e)
                                }}
                                error={touched.grid && Boolean(errors.grid)}
                                helperText={
                                  touched.grid && errors.grid ? errors.grid : ' '
                                }
                              />
                            )}
                          />
                        </Box>

                        {/* QUERY */}
                        <Box
                          sx={{
                            minWidth: 0,
                            flex: { xs: '1 1 auto', md: '1 1 0%' }
                          }}
                        >
                          <TextField
                            name='query'
                            label='Ask about risk, traffic, nearby ports…'
                            value={values.query}
                            onChange={e =>
                              setFieldValue('query', e.target.value)
                            }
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
                            type='submit'
                            variant='contained'
                            size='medium'
                            sx={{
                              px: 3,
                              width: { xs: '100%', md: 'auto' },
                              height: { md: 56 },
                              alignSelf: 'stretch'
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
                        pl: { xs: 0, md: EDGE_CUSHION }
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
              panelUnread={panelUnread} // NEW: pass unread map down
              onPanelViewed={(panelKey) => {
                // NEW: when user opens a panel, mark that panel as read
                setPanelUnread(prev => ({ ...prev, [panelKey]: false }))
              }}
              onRequestClose={() => setSidebarOpen(false)} // sidebar controls the toggle
            />
          </Box>
        )}
      </Box>

      {/* FAB to reopen sidebar when it's closed (md+) */}
      {!sidebarOpen && (
        <Tooltip title='Show panels'>
          <Fab
            color='primary'
            size='small'
            onClick={() => setSidebarOpen(true)}
            sx={{
              position: 'fixed',
              right: 12,
              top: 12,
              display: { xs: 'none', md: 'flex' },
              zIndex: t => t.zIndex.drawer + 1
            }}
            aria-label='Show panels'
          >
            {/* NEW: Badge shows total unread panels if sidebar is hidden */}
            <Badge
              color="warning"
              overlap="circular"
              badgeContent={
                Object.values(panelUnread || {}).filter(Boolean).length || null
              }
            >
              <ViewSidebarIcon />
            </Badge>
          </Fab>
        </Tooltip>
      )}

      {/* Export Dialog (JSON download) */}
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

/**
 * ---------------------------
 * Chat bubble renderer (kept your vibe)
 * ---------------------------
 */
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
      <Typography variant='body2' whiteSpace='pre-line'>
        {text}
      </Typography>
    </Paper>
  )
}
