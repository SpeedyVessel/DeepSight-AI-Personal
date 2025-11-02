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

function isValidMGRS (raw) {
  const s = normalizeGrid(raw)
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
  // ------------------------ ORIGINAL STATE ------------------------
  const [messages, setMessages] = useState([])           // chat bubbles (user + ai)
  const [sections, setSections] = useState(null)         // side panel data from backend
  const [currentGrid, setCurrentGrid] = useState('')     // currently selected grid
  const [sidebarOpen, setSidebarOpen] = useState(true)   // sidebar visible?
  
  // ------------------------ NEW STATE FOR EXPORT MODAL ------------------------
  const [exportOpen, setExportOpen] = useState(false)    // controls export dialog visibility
  const [exportSelection, setExportSelection] = useState({
    chat: true,
    panels: {}
  })
  
  // ------------------------ NEW STATE FOR NOTIFICATIONS ------------------------
  // last time user "saw" the sidebar contents
  const [lastSeenSections, setLastSeenSections] = useState(null)

  // which panels have changed/new info since lastSeenSections
  const [panelUpdates, setPanelUpdates] = useState({})

  // whether there are unseen updates while sidebar is CLOSED (drives the badge on the FAB)
  const [hasUnreadSidebarUpdates, setHasUnreadSidebarUpdates] = useState(false)

  // ------------------------ RECENT COORDS MOCK ------------------------
  const recentCoords = ['32T KT 9876 5432', '36R XS 1111 2222', '18S UJ 2345 6789']

  // ------------------------ EXPORT HELPERS ------------------------
  // build the export JSON based on checkboxes and trigger download
  function handleDoExport () {
    // gather selected panels:
    const chosenPanels = {}
    for (const key of Object.keys(exportSelection.panels || {})) {
      if (exportSelection.panels[key] && sections?.[key]) {
        chosenPanels[key] = sections[key]
      }
    }

    // gather chosen chat messages (AI messages only, by request)
    const chosenChat = exportSelection.chat
      ? messages.filter(m => m.role === 'ai').map(m => ({
          text: m.text,
          ts: m.ts || null
        }))
      : []

    const payload = {
      grid: currentGrid || null,
      exported_at: new Date().toISOString(),
      panels: chosenPanels,
      ai_responses: chosenChat,
    }

    // create blob + download
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `deepsight_export_${Date.now()}.json`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)

    setExportOpen(false)
  }

  // ------------------------ SECTIONS UPDATE LOGIC ------------------------
  // when we get new data from backend (after submit), we update `sections`.
  // BUT we ALSO:
  //   - detect which panels changed
  //   - mark them in panelUpdates
  //   - set hasUnreadSidebarUpdates if sidebar is CLOSED when new data arrives
  //
  function applyNewSections (incomingSections) {
    setSections(prevSections => {
      const newSections = incomingSections ?? null

      // figure out what changed panel by panel
      const updates = {}
      if (newSections && typeof newSections === 'object') {
        for (const key of Object.keys(newSections)) {
          const prevPanel = prevSections?.[key]
          const nextPanel = newSections[key]

          // if no old panel OR data changed (shallow compare via JSON stringify here)
          if (!prevPanel) {
            updates[key] = true
          } else {
            const prevData = JSON.stringify(prevPanel.data ?? null)
            const nextData = JSON.stringify(nextPanel.data ?? null)
            if (prevData !== nextData) {
              updates[key] = true
            }
          }
        }
      }

      // merge new updates into any existing un-read updates
      setPanelUpdates(old => ({ ...old, ...updates }))

      // if new updates dropped while sidebar is CLOSED, mark as unread
      if (!sidebarOpen && Object.keys(updates).length > 0) {
        setHasUnreadSidebarUpdates(true)
      }

      return newSections
    })
  }

  // ------------------------ READ / CLEAR NOTIFS WHEN SIDEBAR OPEN ------------------------
  // This hook says: any time the sidebar is open, whatever `sections` is right now
  // counts as "seen", so clear the notification badges.
  //
  useEffect(() => {
    if (sidebarOpen) {
      setLastSeenSections(sections)
      setHasUnreadSidebarUpdates(false)
      setPanelUpdates({})
    }
  }, [sidebarOpen, sections])

  // ----------------------------------- RENDER -----------------------------------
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
        <Box
          sx={{
            // ORIGINAL base padding, then we dynamically add extra right padding when sidebar is closed
            px: { xs: 2, sm: 3, md: 4 },
            pr: sidebarOpen ? { md: 4 } : { md: 10 }, // << added: give breathing room for Export button vs FAB
            py: 2,
            position: 'relative'
          }}
        >
          <Box sx={{ mx: 'auto', width: '100%', maxWidth: 1400 }}>
            {/* HEADER ROW */}
            <Stack
              direction="row"
              justifyContent="space-between"
              alignItems="center"
              mb={2}
            >
              <Typography variant="h5" fontWeight={600}>DeepSight AI</Typography>

              {/* RIGHT SIDE OF HEADER: timestamp + export */}
              <Stack direction="row" spacing={2} alignItems="center">
                <Typography variant="body2" color="text.secondary">
                  Prototype • Last updated just now
                </Typography>

                {/* Export button opens dialog */}
                <Button
                  size="small"
                  variant="outlined"
                  startIcon={<DownloadIcon />}
                  onClick={() => {
                    // when opening, build default checkbox map from current sections
                    const panelMap = {}
                    if (sections) {
                      Object.keys(sections).forEach(k => {
                        panelMap[k] = true // default all panels checked
                      })
                    }
                    setExportSelection({
                      chat: true,      // default include AI answers
                      panels: panelMap // default include all panels
                    })
                    setExportOpen(true)
                  }}
                >
                  Export
                </Button>
              </Stack>
            </Stack>

            {/* FORMIK / INPUT / CHAT LAYOUT */}
            <Formik
              initialValues={{ grid: '', query: '' }}
              validationSchema={formSchema}
              validateOnBlur
              validateOnChange
              onSubmit={async (values, helpers) => {
                const grid = normalizeGrid(values.grid)
                const query = values.query.trim()

                // add user's message bubble
                const userMSG = { role: 'user', text: query, grid, ts: Date.now() }
                setMessages(m => [...m, userMSG])

                // temp AI "thinking..." bubble that we'll replace
                const tempId = `tmp-${Date.now()}`
                setMessages(m => [
                  ...m,
                  { role: 'ai', text: 'Thinking…', grid, ts: tempId }
                ])

                try {
                  // call backend
                  const data = await analyze({ grid, query })

                  // backend returns summary + sections (your current contract)
                  const replyText = data?.summary || 'No summary returned.'

                  // replace temp bubble with real AI answer
                  setMessages(m =>
                    m.map(msg =>
                      msg.ts === tempId
                        ? { ...msg, ts: Date.now() + 1, text: replyText }
                        : msg
                    )
                  )

                  // store new sections, WITH notification logic
                  applyNewSections(data?.sections ?? null)

                  // track the grid we just asked about
                  setCurrentGrid(grid)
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
                  // reset just the query field for convenience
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
                        <Box sx={{ display: 'flex', alignItems: 'stretch', flex: '0 0 auto' }}>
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
              // NEW: which panels are marked "Updated"
              panelUpdates={panelUpdates}
              // sidebar calls this when you hit the X / close button
              onRequestClose={() => {
                setSidebarOpen(false)
                // NOTE: do NOT clear notifications here, because:
                // - after closing, new data could arrive
                // - we want the FAB to light up if new data arrives while closed
              }}
            />
          </Box>
        )}
      </Box>

      {/* Reopen FAB when sidebar is closed (md+) */}
      {!sidebarOpen && (
        <Tooltip title="Show panels">
          {/* Badge shows a dot if there's unseen updates */}
          <Badge
            color="error"
            variant="dot"
            invisible={!hasUnreadSidebarUpdates} // hide if no unread
            overlap="circular"
            anchorOrigin={{ vertical: 'top', horizontal: 'left' }}
            sx={{
              position: 'fixed',
              right: 12,
              top: 12,
              display: { xs: 'none', md: 'flex' },
              zIndex: (t) => t.zIndex.drawer + 1
            }}
          >
            <Fab
              color="primary"
              size="small"
              onClick={() => {
                setSidebarOpen(true)
                // user is now gonna "view" updates → clear unread
                setHasUnreadSidebarUpdates(false)
                setLastSeenSections(sections)
                setPanelUpdates({})
              }}
              aria-label="Show panels"
            >
              <ViewSidebarIcon />
            </Fab>
          </Badge>
        </Tooltip>
      )}

      {/* EXPORT DIALOG */}
      <Dialog
        open={exportOpen}
        onClose={() => setExportOpen(false)}
        maxWidth="xs"
        fullWidth
      >
        <DialogTitle>Export Data</DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            Choose what to include in the JSON download.
          </Typography>

          <FormGroup sx={{ mb: 2 }}>
            <FormControlLabel
              control={
                <Checkbox
                  checked={exportSelection.chat}
                  onChange={e =>
                    setExportSelection(sel => ({
                      ...sel,
                      chat: e.target.checked
                    }))
                  }
                />
              }
              label="AI responses from this chat"
            />
          </FormGroup>

          <Typography variant="subtitle2" sx={{ mt: 1, mb: 1 }}>
            Panels
          </Typography>
          <FormGroup>
            {sections &&
              Object.keys(sections).map(key => (
                <FormControlLabel
                  key={key}
                  control={
                    <Checkbox
                      checked={!!exportSelection.panels[key]}
                      onChange={e =>
                        setExportSelection(sel => ({
                          ...sel,
                          panels: {
                            ...sel.panels,
                            [key]: e.target.checked
                          }
                        }))
                      }
                    />
                  }
                  label={key}
                />
              ))}
            {!sections && (
              <Typography variant="body2" color="text.disabled">
                (No panel data available yet)
              </Typography>
            )}
          </FormGroup>
        </DialogContent>

        <DialogActions>
          <Button onClick={() => setExportOpen(false)}>Cancel</Button>
          <Button
            onClick={handleDoExport}
            variant="contained"
            startIcon={<DownloadIcon />}
          >
            Download JSON
          </Button>
        </DialogActions>
      </Dialog>
    </ThemeProvider>
  )
}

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
      <Typography variant="body2" whiteSpace="pre-line">{text}</Typography>
    </Paper>
  )
}
