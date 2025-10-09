import { Box, Typography, Chip, Accordion, AccordionSummary, AccordionDetails, Divider } from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";

export default function SidebarPanels({ grid }) {
  return (
    <Box
      sx={{
        width: "100%",
        height: "calc(100vh - 32px)", // matches Container py:2 (16 + 16)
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
        <Chip size="small" sx={{ bgcolor: "rgba(255,255,255,0.2)", color: "inherit" }} label={grid ? `Grid: ${grid}` : "—"} />
      </Box>

      <Divider />

      <Box sx={{ p: 1.5, overflow: "auto", flex: 1 }}>
        <Accordion defaultExpanded disableGutters sx={{ "&:before": { display: "none" } }}>
          <AccordionSummary expandIcon={<ExpandMoreIcon />}><Typography fontWeight={600}>Risk Posture</Typography></AccordionSummary>
          <AccordionDetails><Typography variant="body2" color="text.secondary">MEDIUM (demo). Updates every 5–10 min.</Typography></AccordionDetails>
        </Accordion>
        <Divider sx={{ my: 1 }} />
        <Accordion disableGutters sx={{ "&:before": { display: "none" } }}>
          <AccordionSummary expandIcon={<ExpandMoreIcon />}><Typography fontWeight={600}>Weather</Typography></AccordionSummary>
          <AccordionDetails><Typography variant="body2" color="text.secondary">Moderate seas, no severe storms (demo).</Typography></AccordionDetails>
        </Accordion>
        <Divider sx={{ my: 1 }} />
        <Accordion disableGutters sx={{ "&:before": { display: "none" } }}>
          <AccordionSummary expandIcon={<ExpandMoreIcon />}><Typography fontWeight={600}>Pirate Activity</Typography></AccordionSummary>
          <AccordionDetails><Typography variant="body2" color="text.secondary">Two incidents within 180nm (demo).</Typography></AccordionDetails>
        </Accordion>
        <Divider sx={{ my: 1 }} />
        <Accordion disableGutters sx={{ "&:before": { display: "none" } }}>
          <AccordionSummary expandIcon={<ExpandMoreIcon />}><Typography fontWeight={600}>Vessel Risk</Typography></AccordionSummary>
          <AccordionDetails><Typography variant="body2" color="text.secondary">No abnormal AIS gaps detected (demo).</Typography></AccordionDetails>
        </Accordion>
      </Box>
    </Box>
  );
}
