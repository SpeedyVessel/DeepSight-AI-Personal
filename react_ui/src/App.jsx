import { useState } from "react";
import { Formik } from "formik";
import * as Yup from "yup";
import SidebarPanels from "./SidebarPanels";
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
} from "@mui/material";

// --- MGRS helpers (JS) ---
const normalizeGrid = (s) => (s || "").replace(/\s+/g, " ").trim().toUpperCase();

function isValidMGRS(raw) {
  const s = normalizeGrid(raw);
  const mConcat = s.match(/^(\d{1,2})([C-HJ-NP-X])\s*([A-HJ-NP-Z]{2})\s*(\d{2,10})$/);
  if (mConcat) {
    const zone = parseInt(mConcat[1], 10);
    if (zone < 1 || zone > 60) return false;
    const digits = mConcat[4];
    if (digits.length % 2 !== 0 || digits.length > 10) return false;
    const half = digits.length / 2;
    const e = digits.slice(0, half);
    const n = digits.slice(half);
    return /^\d+$/.test(e) && /^\d+$/.test(n);
  }
  const mSplit = s.match(/^(\d{1,2})([C-HJ-NP-X])\s*([A-HJ-NP-Z]{2})\s*(\d{1,5})\s+(\d{1,5})$/);
  if (mSplit) {
    const zone = parseInt(mSplit[1], 10);
    if (zone < 1 || zone > 60) return false;
    const e = mSplit[4], n = mSplit[5];
    if (e.length !== n.length) return false;
    if (e.length < 1 || e.length > 5) return false;
    return /^\d+$/.test(e) && /^\d+$/.test(n);
  }
  return false;
}

// Yup schema
const formSchema = Yup.object({
  grid: Yup.string()
    .transform((v) => normalizeGrid(v))
    .required("Grid is required")
    .test("mgrs", "Enter a valid MGRS (e.g., 32T KT 9876 5432)", (v) => !!v && isValidMGRS(v)),
  query: Yup.string().trim().min(3, "Please enter a meaningful question").required("Question is required"),
});

// === THEME (Option A: global input sizing) ===
const theme = createTheme({
  palette: { mode: "light", primary: { main: "#4f46e5" } },
  shape: { borderRadius: 16 },
  components: {
    MuiTextField: {
      defaultProps: {
        size: "medium",
        fullWidth: true,
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          minHeight: 56, // comfy default height
          "& .MuiInputBase-input": {
            paddingTop: 10,   // ~1.25 * 8px
            paddingBottom: 10,
          },
        },
      },
    },
    MuiAutocomplete: {
      defaultProps: {
        fullWidth: true,
      },
      styleOverrides: {
        inputRoot: {
          minHeight: 56,
          paddingTop: "0 !important",
          paddingBottom: "0 !important",
        },
      },
    },
  },
});

export default function App() {
  const [messages, setMessages] = useState([
    {
      role: "ai",
      text: "Hi! Enter grid coordinates and a question. I'll return a mock response for the prototype.",
      ts: Date.now(),
    },
  ]);

  const recentCoords = ["32T KT 9876 5432", "36R XS 1111 2222", "18S UJ 2345 6789"];

  // fixed sidebar width (px)
  const panelWidth = 360;

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />

      {/* Viewport-wide 2-column grid:
          col 1 = left content (1fr), col 2 = fixed sidebar (360px) */}
      <Box
        sx={{
          minHeight: "100vh",
          display: "grid",
          gridTemplateColumns: { xs: "1fr", md: `minmax(0, 1fr) ${panelWidth}px` },
          bgcolor: "background.default",
        }}
      >
        {/* LEFT COLUMN */}
        <Box sx={{ px: { xs: 2, sm: 3, md: 4 }, py: 2 }}>
          <Box sx={{ mx: "auto", width: "100%", maxWidth: 1400 }}>
            {/* Header */}
            <Stack direction="row" justifyContent="space-between" alignItems="center" mb={2}>
              <Typography variant="h5" fontWeight={600}>DeepSight AI</Typography>
              <Typography variant="body2" color="text.secondary">Prototype • Last updated just now</Typography>
            </Stack>

            <Formik
              initialValues={{ grid: "", query: "" }}
              validationSchema={formSchema}
              validateOnBlur
              validateOnChange
              onSubmit={(values, helpers) => {
                const grid = normalizeGrid(values.grid);
                const query = values.query.trim();

                const userMSG = { role: "user", text: query, grid, ts: Date.now() };
                const replyText = buildMockReply({ query: userMSG.text, grid });

                setMessages((m) => [
                  ...m,
                  userMSG,
                  { role: "ai", text: replyText, grid, ts: Date.now() + 1 },
                ]);

                helpers.setValues({ grid: values.grid, query: "" });
                helpers.setTouched({ grid: false, query: false });
                helpers.setErrors({});
                helpers.setSubmitting(false);
              }}
            >
              {({ values, errors, touched, handleBlur, setFieldValue, handleSubmit, isValid, isSubmitting }) => (
                <Grid container direction="column" sx={{ minHeight: 0 }}>
                  {/* FORM ROW */}
                  <Grid item>
                    <form onSubmit={handleSubmit}>
                      <Grid
                        container
                        spacing={2}
                        alignItems="stretch"  // bonus: make all cells same row height
                        sx={{ p: 2, bgcolor: "background.paper", boxShadow: 1, borderRadius: 3, mb: 3, width: "100%" }}
                      >
                        {/* Grid coordinate input */}
                        <Grid item xs={12} md={4}>
                          <Autocomplete
                            freeSolo
                            options={recentCoords}
                            inputValue={values.grid}
                            onInputChange={(_, v) => setFieldValue("grid", (v || "").toUpperCase())}
                            onChange={(_, v) => setFieldValue("grid", (v || "").toUpperCase())}
                            renderInput={(params) => (
                              <TextField
                                {...params}
                                name="grid"
                                label="MGRS Grid Coordinates"
                                onBlur={(e) => {
                                  const norm = normalizeGrid(e.target.value);
                                  setFieldValue("grid", norm, true);
                                  handleBlur(e);
                                }}
                                error={touched.grid && Boolean(errors.grid)}
                                helperText={touched.grid && errors.grid ? errors.grid : " "}
                              />
                            )}
                          />
                        </Grid>

                        {/* Query input */}
                        <Grid item xs={12} md={7}>
                          <TextField
                            name="query"
                            label="Ask about risk, traffic, nearby ports…"
                            value={values.query}
                            onChange={(e) => setFieldValue("query", e.target.value)}
                            onBlur={handleBlur}
                            error={touched.query && Boolean(errors.query)}
                            helperText={touched.query && errors.query ? errors.query : " "}
                          />
                        </Grid>

                        {/* Submit button — matches input height on md+ */}
                        <Grid item xs={12} md="auto" sx={{ display: "flex" }}>
                          <Button
                            type="submit"
                            variant="contained"
                            size="medium"
                            sx={{
                              px: 3,
                              width: { xs: "100%", md: "auto" },
                              height: { md: 56 },   // bonus: align with inputs
                              alignSelf: "stretch",
                            }}
                            disabled={!isValid || isSubmitting || !values.grid || !values.query}
                          >
                            Submit
                          </Button>
                        </Grid>
                      </Grid>
                    </form>
                  </Grid>

                  {/* MESSAGES */}
                  <Grid item xs zeroMinWidth sx={{ minHeight: 0 }}>
                    <Grid container justifyContent="center" sx={{ height: "100%", overflow: "auto" }}>
                      <Grid item xs={12} md={10} lg={8}>
                        <Stack spacing={1.5} sx={{ py: 1 }}>
                          {messages.map((m, i) => (
                            <MessageBubble key={i} role={m.role} text={m.text} />
                          ))}
                        </Stack>
                      </Grid>
                    </Grid>
                  </Grid>
                </Grid>
              )}
            </Formik>
          </Box>
        </Box>

        {/* RIGHT COLUMN: sidebar */}
        <Box
          sx={{
            display: { xs: "none", md: "block" },
            borderLeft: 1,
            borderColor: "divider",
            height: "100vh",
            position: "sticky",
            top: 0,
            backgroundColor: "background.paper",
          }}
        >
          <SidebarPanels grid={null} />
        </Box>
      </Box>
    </ThemeProvider>
  );
}

// --- Message bubble (JS) ---
function MessageBubble({ role, text }) {
  const isUser = role === "user";
  return (
    <Paper
      elevation={1}
      sx={{
        alignSelf: isUser ? "flex-end" : "flex-start",
        bgcolor: isUser ? "primary.main" : "background.paper",
        color: isUser ? "primary.contrastText" : "text.primary",
        px: 2,
        py: 1.5,
        width: "fit-content",
        maxWidth: { xs: "85%", md: "70%" },
        borderRadius: 3,
      }}
    >
      <Typography variant="body2" whiteSpace="pre-line">{text}</Typography>
    </Paper>
  );
}

// --- demo reply (JS) ---
function buildMockReply({ query, grid }) {
  const where = grid ? ` at ${grid}` : "";
  const lines = [
    `you asked: "${query}"`,
    `Risk posture${where}: MEDIUM (demo).`,
    `Key drivers: limited AIS density, moderate historical incidents, fair weather window (48h).`,
    `Next steps: verify vessel intent, request updated METOC, and review local notices to mariners.`,
  ];
  return lines.join("\n");
}
