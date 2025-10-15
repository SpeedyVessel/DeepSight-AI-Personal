
import {
  Box, Typography, Chip, Accordion, AccordionSummary, AccordionDetails, Divider, Stack
} from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";

// human-friendly titles if your backend uses machine keys
const TITLE_MAP = {
  risk_posture: "Risk Posture",
  weather: "Weather",
  pirate_activity: "Pirate Activity",
  piracy: "Pirate Activity",
  vessel_risk: "Vessel Risk",
  traffic: "Traffic",
  ports: "Nearby Ports",
};

export default function SidebarPanels({ grid, sections }) {
  // Filter to sections that actually have real data
  const entries = Object.entries(sections || {}).filter(
    ([, val]) => val && val.data != null
  );

  return (
    <Box
      sx={{
        width: "100%",
        height: "calc(100vh - 32px)",
        position: "sticky",
        top: 16,
        bgcolor: "background.paper",
        borderLeft: 1,
        borderColor: "divider",
        boxShadow: 1,
        borderRadius: 0,
        display: "flex",
        flexDirection: "column",
      }}
    >
      {/* Header */}
      <Box
        sx={(theme) => ({
          bgcolor: theme.palette.primary.main,
          color: theme.palette.primary.contrastText,
          px: 2,
          py: 1.25,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        })}
      >
        <Typography variant="subtitle1" fontWeight={700}>DeepSight AI</Typography>
        <Chip
          size="small"
          sx={{ bgcolor: "rgba(255,255,255,0.2)", color: "inherit" }}
          label={grid ? `Grid: ${grid}` : "—"}
        />
      </Box>

      <Divider />

      <Box sx={{ p: 1.5, overflow: "auto", flex: 1 }}>
        {entries.length === 0 ? (
          // Nothing to show yet → render nothing but the header (no demo text)
          null
        ) : (
          entries.map(([key, val]) => (
            <Box key={key} sx={{ mb: 1 }}>
              <Accordion disableGutters sx={{ "&:before": { display: "none" } }}>
                <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                  <Stack direction="row" spacing={1} alignItems="center">
                    <Typography fontWeight={600}>
                      {TITLE_MAP[key] || key}
                    </Typography>
                    {/* If you still want a tiny status hint, keep this.
                        Otherwise remove the Chip to be ultra-minimal. */}
                    {val.status && (
                      <Chip
                        size="small"
                        label={val.status}
                        color={val.status === "done" ? "success" : val.status === "error" ? "error" : "default"}
                        variant={val.status === "done" ? "filled" : "outlined"}
                      />
                    )}
                  </Stack>
                </AccordionSummary>
                <AccordionDetails>
                  {renderReal(val.data)}
                </AccordionDetails>
              </Accordion>
              <Divider sx={{ my: 1 }} />
            </Box>
          ))
        )}
      </Box>
    </Box>
  );
}

function renderReal(data) {
  // Only real data:
  if (data == null) return null;
  if (typeof data === "string") {
    return <Typography variant="body2" whiteSpace="pre-line">{data}</Typography>;
  }
  return (
    <Typography
      variant="body2"
      component="pre"
      sx={{ m: 0, fontFamily: "monospace", whiteSpace: "pre-wrap" }}
    >
      {JSON.stringify(data, null, 2)}
    </Typography>
  );
}
 