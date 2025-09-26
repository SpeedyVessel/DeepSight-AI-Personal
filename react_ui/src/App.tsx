import { useState } from 'react'
import { Formik } from "formik";
import {ThemeProvider, // Provides theme values(colors, spacing, radius) to all MUI components.
   createTheme, //Builds a custom theme object.
   CssBaseline, // normalizes browser styles in a Material-friendly way.
   Container, Box, Stack, Button, Paper, Typography, //Layout & basic UI pieces
   TextField, Autocomplete // Inputs and the coordinate dropdown
} from "@mui/material"; 

//A small message type so Typescript will help avoid silly mistakes.
type Msg = {role: "user" | "ai"; text: string; grid?: string; ts: number};

const theme = createTheme({
  palette: {
    mode: "light",
    primary: {main: "#4f46e5"}, // indigo color can adjust this to something different later.
  },
  shape: {borderRadius: 16}, //round corners across components
});

export default function App(){

  const [messages, setMessages] = useState<Msg[]>([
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

    {/* FULL-SCREEN LAYOUT */}
    <Box sx={{ minHeight: "100vh", display: "flex", flexDirection: "column", bgcolor: "background.default" }}>
      {/* Fluid container: goes full width, with responsive side padding */}
      <Container maxWidth={false} disableGutters sx={{ px: { xs: 2, sm: 3, md: 4 }, py: 2, flex: 1, display: "flex", flexDirection: "column" }}>
        {/* Header */}
        <Stack direction="row" justifyContent="space-between" alignItems="flex-end" mb={2}>
          <Typography variant="h5" fontWeight={600}>DeepSight AI</Typography>
          <Typography variant="body2" color="text.secondary">Prototype • Last updated just now</Typography>
        </Stack>

        {/* Query Row */}
        <Formik
          initialValues={{grid: "", query: ""}}
          onSubmit={(values, helpers) => {
            const grid = values.grid;
            const query = values.query.trim();
            if (!grid || !query) { helpers.setSubmitting(false); return; }

            const userMSG: Msg = {
              role: "user",
              text: query,
              grid,
              ts: Date.now(),
            };

            const replyText = buildMockReply({ query: userMSG.text, grid });

            setMessages((m) => [
              ...m,
              userMSG,
              { role: "ai", text: replyText, grid, ts: Date.now() + 1 },
            ]);

            helpers.setFieldValue("query", "");
            helpers.setSubmitting(false);
          }}
        >
        {({ values, handleSubmit, setFieldValue }) => (
              <Box
                component="form"
                onSubmit={handleSubmit}
                sx={{
                  p: 2,
                  bgcolor: "background.paper",
                  boxShadow: 1,
                  borderRadius: 3,
                  mb: 3,
                  width: "100%",
                }}
              >
                <Stack direction={{ xs: "column", md: "row" }} spacing={2} alignItems={{ md: "center" }} sx={{ width: "100%" }}>
                  {/* Grid input (Autocomplete) bound to Formik */}
                  <Autocomplete
                    freeSolo
                    options={recentCoords}
                    inputValue={values.grid}
                    onInputChange={(_, v) => setFieldValue("grid", v.toUpperCase())}
                    onChange={(_, v) => setFieldValue("grid", (v || "").toUpperCase())}
                    renderInput={(params) => (
                      <TextField {...params} label="MGRS Grid Coordinates" size="small" />
                    )}
                    fullWidth
                    sx={{ flexBasis: 360, flexGrow: 1 }}
                  />

                  {/* Query input bound to Formik */}
                  <TextField
                    label="Ask about risk, traffic, nearby ports…"
                    size="small"
                    value={values.query}
                    onChange={(e) => setFieldValue("query", e.target.value)}
                    sx={{ flexGrow: 2 }}
                    fullWidth
                  />

                  {/* Submit */}
                  <Button
                    type="submit"
                    variant="contained"
                    size="medium"
                    sx={{ px: 3, width: { xs: "100%", md: "auto" } }}
                  >
                    Submit
                  </Button>
                </Stack>
              </Box>
            )}
          </Formik>


        {/* Messages take the remaining height and scroll if needed */}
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

function MessageBubble({
  role,
  text,
}: {
  role: "user" | "ai";
  text: string;
}) {
  const isUser = role ==="user";
  return(
    <Paper
      elevation={1}
      sx={{
        alignSelf: isUser ? "flex-end" : "flex-start",
        bgcolor: isUser ? "primary.main" : "background.paper",
        color: isUser ? "primary.contrastText": "text.primary",
        px: 2,
        py: 1.5,
        width: "100%",
        maxWidth: "100%",
        borderRadius: 3,
      }}
    >
      <Typography variant ="body2" whiteSpace="pre-line">
        {text}
      </Typography>
    </Paper>
  )
}

// For demo only: fake Ai response so UX can be tested before wiring the backend.
function buildMockReply({
  query,
  grid,
}: {
  query: string;
  grid?: string;
}) {
  const where = grid? ` at ${grid}` : "";
  const lines = [
    `Risk poster${where}: MEDIUM (demo).`,
    `Key drivers: limited AIS density, moderate historical incidents, fair weather window (48h).`,
    `Next steps: verify vessel intent, request updated METOC, and review local notices to marines.`,
  ];
  if (query) lines.unshift(`you asked: "${query}"`);
  return lines.join("\n");
}