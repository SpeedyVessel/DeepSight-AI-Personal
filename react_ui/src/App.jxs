import { useState } from "react";
import { Formik } from "formik";
import * as Yup from "yup";
import {
  ThemeProvider,
  createTheme,
  CssBaseline,
  Container, Box, Stack, Button, Paper, Typography,
  TextField, Autocomplete
} from "@mui/material";

// --- MGRS helpers (JS) ---
const normalizeGrid = (s) =>
  (s || "").replace(/\s+/g, " ").trim().toUpperCase();

/**
 * Accepts:
 *  "32T KT 9876 5432", "32TKT98765432", "18S UJ 234 567"
 * Rules:
 *  - Zone 1–60
 *  - Band C–X (excluding I, O)
 *  - 100km letters (excluding I, O)
 *  - Easting/Northing 1–5 digits each, equal length (split) OR even total 2–10 (concat)
 */
function isValidMGRS(raw) {
  const s = normalizeGrid(raw);

  // concatenated digits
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

  // split digits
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
  query: Yup.string()
    .trim()
    .min(3, "Please enter a meaningful question")
    .required("Question is required"),
});

const theme = createTheme({
  palette: { mode: "light", primary: { main: "#4f46e5" } },
  shape: { borderRadius: 16 },
});

export default function App() {
  const [messages, setMessages] = useState([
    {
      role: "ai",
      text: "Hi! Enter grid coordinates and a question. I'll return a mock response for the prototype.",
      ts: Date.now(),
    },
  ]);

  const recentCoords = [
    "32T KT 9876 5432",
    "36R XS 1111 2222",
    "18S UJ 2345 6789",
  ];

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />

      <Box sx={{ minHeight: "100vh", display: "flex", flexDirection: "column", bgcolor: "background.default" }}>
        <Container maxWidth={false} disableGutters sx={{ px: { xs: 2, sm: 3, md: 4 }, py: 2, flex: 1, display: "flex", flexDirection: "column" }}>
          {/* Header */}
          <Stack direction="row" justifyContent="space-between" alignItems="flex-end" mb={2}>
            <Typography variant="h5" fontWeight={600}>DeepSight AI</Typography>
            <Typography variant="body2" color="text.secondary">Prototype • Last updated just now</Typography>
          </Stack>

          {/* Query Row (Formik) */}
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

              // keep grid; clear question
              helpers.setFieldValue("query", "");
              helpers.setSubmitting(false);
            }}
          >
            {({ values, errors, touched, handleBlur, setFieldValue, handleSubmit, isValid, isSubmitting }) => (
              <Box
                component="form"
                onSubmit={handleSubmit}
                sx={{ p: 2, bgcolor: "background.paper", boxShadow: 1, borderRadius: 3, mb: 3, width: "100%" }}
              >
                <Stack direction={{ xs: "column", md: "row" }} spacing={2} alignItems={{ md: "center" }} sx={{ width: "100%" }}>
                  {/* Grid with Autocomplete */}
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
                        size="small"
                        onBlur={(e) => {
                          const norm = normalizeGrid(e.target.value);
                          setFieldValue("grid", norm, true); // true => validate after setting
                          handleBlur(e);
                        }}
                        error={touched.grid && Boolean(errors.grid)}
                        helperText={touched.grid && errors.grid ? errors.grid : " "}
                      />
                    )}
                    fullWidth
                    sx={{ flexBasis: 360, flexGrow: 1 }}
                  />

                  {/* Query */}
                  <TextField
                    name="query"
                    label="Ask about risk, traffic, nearby ports…"
                    size="small"
                    value={values.query}
                    onChange={(e) => setFieldValue("query", e.target.value)}
                    onBlur={handleBlur}
                    error={touched.query && Boolean(errors.query)}
                    helperText={touched.query && errors.query ? errors.query : " "}
                    sx={{ flexGrow: 2 }}
                    fullWidth
                  />

                  {/* Submit */}
                  <Button
                    type="submit"
                    variant="contained"
                    size="medium"
                    sx={{ px: 3, width: { xs: "100%", md: "auto" } }}
                    disabled={!isValid || isSubmitting || !values.grid || !values.query}
                  >
                    Submit
                  </Button>
                </Stack>
              </Box>
            )}
          </Formik>

          {/* Messages */}
          <Box sx={{ flex: 1, overflow: "auto" }}>
            <Stack spacing={1.5} sx={{ width: "100%" }}>
              {messages.map((m, i) => (
                <MessageBubble key={i} role={m.role} text={m.text} />
              ))}
            </Stack>
          </Box>
        </Container>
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
        px: 2, py: 1.5, width: "100%", maxWidth: "100%", borderRadius: 3,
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
