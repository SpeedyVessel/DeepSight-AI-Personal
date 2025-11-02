import {
  Box,
  Typography,
  Chip,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Divider,
  Stack,
  IconButton
} from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import CloseIcon from "@mui/icons-material/Close";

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

// NOTE: we added two new props:
// - panelUpdates: { [panelKey]: true } for panels with "new" data
// - onRequestClose: callback so the sidebar can tell App "close me"
export default function SidebarPanels({ grid, sections, panelUpdates, onRequestClose }) {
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
        {/* LEFT SIDE OF HEADER: title + grid chip */}
        <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
          <Typography variant="subtitle1" fontWeight={700}>DeepSight AI</Typography>
          <Chip
            size="small"
            sx={{ bgcolor: "rgba(255,255,255,0.2)", color: "inherit" }}
            label={grid ? `Grid: ${grid}` : "—"}
          />
        </Box>

        {/* RIGHT SIDE OF HEADER: close button for the sidebar */}
        <IconButton
          size="small"
          onClick={onRequestClose}
          sx={{
            color: "inherit",
            ml: 1,
            "&:hover": {
              bgcolor: "rgba(255,255,255,0.15)"
            }
          }}
          aria-label="Close sidebar"
        >
          <CloseIcon fontSize="small" />
        </IconButton>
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

                    {/* NEW: If this panel has unseen/just-updated data, show a tiny "Updated" chip */}
                    {panelUpdates?.[key] && (
                      <Chip
                        size="small"
                        color="secondary"
                        variant="filled"
                        label="Updated"
                      />
                    )}

                    {/* If you still want a tiny status hint, keep this.
                        Otherwise remove the Chip to be ultra-minimal. */}
                    {val.status && (
                      <Chip
                        size="small"
                        label={val.status}
                        color={
                          val.status === "done"
                            ? "success"
                            : val.status === "error"
                            ? "error"
                            : "default"
                        }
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
    return (
      <Typography variant="body2" whiteSpace="pre-line">
        {data}
      </Typography>
    );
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
