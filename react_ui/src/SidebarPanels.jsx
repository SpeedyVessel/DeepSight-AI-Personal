import {
  Box,
  Typography,
  Chip,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Divider,
  Stack,
  IconButton,
  Tooltip,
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

export default function SidebarPanels({ grid, sections, onRequestClose }) {
  // Filter to sections that actually have real data
  const entries = Object.entries(sections || {}).filter(
    ([, val]) => val && val.data != null
  );

  return (
    <Box
      sx={{
        width: "100%",
        height: "100vh",
        position: "sticky",
        top: 0,
        bgcolor: "background.paper",
        borderLeft: 1,
        borderColor: "divider",
        boxShadow: 1,
        borderRadius: 0,
        display: "flex",
        flexDirection: "column",
      }}
    >
      {/* HEADER BAR */}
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
        {/* Left side: title + grid chip */}
        <Stack
          direction="row"
          spacing={1.5}
          alignItems="center"
          sx={{ minWidth: 0 }} // so chip doesn't blow up layout
        >
          <Typography
            variant="subtitle1"
            fontWeight={700}
            noWrap
            sx={{ lineHeight: 1.2 }}
          >
            DeepSight AI
          </Typography>

          <Chip
            size="small"
            sx={{
              bgcolor: "rgba(255,255,255,0.2)",
              color: "inherit",
              maxWidth: 160,
              "& .MuiChip-label": {
                px: 1,
                whiteSpace: "nowrap",
                textOverflow: "ellipsis",
                overflow: "hidden",
              },
            }}
            label={grid ? `Grid: ${grid}` : "—"}
          />
        </Stack>

        {/* Right side: close / collapse / notifications trigger */}
        <Tooltip title="Hide panels">
          <IconButton
            size="small"
            onClick={onRequestClose}
            sx={{
              color: "inherit",
              bgcolor: "rgba(255,255,255,0.18)",
              "&:hover": {
                bgcolor: "rgba(255,255,255,0.28)",
              },
              borderRadius: 2,
              p: 0.5,
            }}
          >
            <CloseIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      </Box>

      <Divider />

      {/* BODY */}
      <Box sx={{ p: 1.5, overflow: "auto", flex: 1 }}>
        {entries.length === 0 ? (
          // If no data, don't render fake content. Just leave it empty.
          <Typography
            variant="body2"
            color="text.secondary"
            sx={{ fontStyle: "italic", px: 1, py: 2 }}
          >
            No panel data yet.
          </Typography>
        ) : (
          entries.map(([key, val]) => (
            <Box key={key} sx={{ mb: 1 }}>
              <Accordion
                disableGutters
                sx={{
                  "&:before": { display: "none" },
                  boxShadow: "none",
                  borderRadius: 2,
                  border: 1,
                  borderColor: "divider",
                  bgcolor: "background.default",
                }}
              >
                <AccordionSummary
                  expandIcon={<ExpandMoreIcon />}
                  sx={{
                    minHeight: 40,
                    "& .MuiAccordionSummary-content": {
                      my: 0.5,
                    },
                  }}
                >
                  <Stack direction="row" spacing={1} alignItems="center">
                    <Typography fontWeight={600} variant="body2">
                      {TITLE_MAP[key] || key}
                    </Typography>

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
                        variant={
                          val.status === "done" ? "filled" : "outlined"
                        }
                        sx={{ height: 20, fontSize: "0.7rem" }}
                      />
                    )}
                  </Stack>
                </AccordionSummary>

                <AccordionDetails sx={{ pt: 0, pb: 1 }}>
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
      sx={{
        m: 0,
        fontFamily: "monospace",
        whiteSpace: "pre-wrap",
        wordBreak: "break-word",
        fontSize: "0.8rem",
        lineHeight: 1.4,
      }}
    >
      {JSON.stringify(data, null, 2)}
    </Typography>
  );
}
