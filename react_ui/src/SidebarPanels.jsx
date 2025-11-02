import React from "react";
import {
  Box,
  Typography,
  Chip,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Divider,
  Stack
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

export default function SidebarPanels({
  grid,
  sections,
  panelUnread,      // NEW: { panelKey: true/false }
  onPanelViewed,    // NEW: callback(panelKey) when user expands that panel
  onRequestClose,   // existing: close the sidebar
}) {
  // Filter to sections that actually have real data
  const entries = Object.entries(sections || {}).filter(
    ([, val]) => val && val.data != null
  );

  // NEW: track which accordion is expanded
  const [expandedKey, setExpandedKey] = React.useState(null);

  // NEW: handle panel open/close.
  // if opening, notify parent so we can clear the "NEW" badge for that panel
  function handleToggle(key) {
    setExpandedKey(prev => {
      const next = prev === key ? null : key;
      if (next === key && onPanelViewed) {
        onPanelViewed(key);
      }
      return next;
    });
  }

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
        <Stack direction="row" spacing={1} alignItems="center">
          <Typography variant="subtitle1" fontWeight={700}>
            DeepSight AI
          </Typography>
          <Chip
            size="small"
            sx={{ bgcolor: "rgba(255,255,255,0.2)", color: "inherit" }}
            label={grid ? `Grid: ${grid}` : "—"}
          />
        </Stack>

        {/* Close / hide button for sidebar */}
        <Chip
          size="small"
          onClick={onRequestClose}
          icon={<CloseIcon sx={{ color: "inherit !important" }} />}
          label="Hide"
          sx={{
            bgcolor: "rgba(0,0,0,0.2)",
            color: "inherit",
            cursor: "pointer",
            "& .MuiChip-icon": { color: "inherit" },
          }}
        />
      </Box>

      <Divider />

      <Box sx={{ p: 1.5, overflow: "auto", flex: 1 }}>
        {entries.length === 0 ? (
          // Nothing to show yet → render nothing but the header
          null
        ) : (
          entries.map(([key, val]) => (
            <Box key={key} sx={{ mb: 1 }}>
              <Accordion
                disableGutters
                expanded={expandedKey === key}
                onChange={() => handleToggle(key)}
                sx={{
                  "&:before": { display: "none" },
                  borderRadius: 2,
                  border: "1px solid",
                  borderColor: "divider",
                  boxShadow: 1,
                }}
              >
                <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                  {/* Header row inside each accordion */}
                  <Stack
                    direction="row"
                    spacing={1}
                    alignItems="center"
                    sx={{ width: "100%", justifyContent: "space-between" }}
                  >
                    <Stack direction="row" spacing={1} alignItems="center">
                      <Typography fontWeight={600}>
                        {TITLE_MAP[key] || key}
                      </Typography>

                      {/* NEW: show a "NEW" chip if this panel has unread updates */}
                      {panelUnread?.[key] && (
                        <Chip
                          size="small"
                          label="NEW"
                          color="warning"
                          sx={{
                            height: 20,
                            fontSize: "0.7rem",
                            fontWeight: 600,
                            textTransform: "uppercase",
                          }}
                        />
                      )}
                    </Stack>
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
