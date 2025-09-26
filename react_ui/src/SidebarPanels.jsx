import { Box, Paper, Stack, Typography, Chip, Accordion, AccordionSummary, AccordionDetails, Divider } from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";

export default function SidebarPanels({ grid }) {
  return (
    <Paper
      elevation={2}
      sx={{
        width: 360,
        flexShrink: 0,            // <- don’t allow the panel to shrink
        borderRadius: 3,
        overflow: "hidden",       // <- header radius looks clean
        position: "sticky",       // <- optional: keep it visible on scroll
        top: 16                   // <- distance from top when sticky
      }}
    >
      {/* Blue header bar */}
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
        <Typography variant="subtitle1" fontWeight={700}>
          DeepSight AI
        </Typography>
        <Chip
          size="small"
          variant="filled"
          sx={{ bgcolor: "rgba(255,255,255,0.2)", color: "inherit" }}
          label={grid ? `Grid: ${grid}` : "No grid"}
        />
      </Box>

      <Stack spacing={0}>
        <Divider />

        <IntelAccordion title="Risk Posture"    content="MEDIUM (demo). Updates every 5–10 min." defaultExpanded />
        <Divider />
        <IntelAccordion title="Weather"         content="Moderate seas, no severe storms (demo)." />
        <Divider />
        <IntelAccordion title="Pirate Activity" content="Two incidents in last 48h within 180nm (demo)." />
        <Divider />
        <IntelAccordion title="Vessel Risk"     content="No abnormal AIS gaps detected (demo)." />
      </Stack>
    </Paper>
  );
}

function IntelAccordion({ title, content, defaultExpanded }) {
  return (
    <Accordion elevation={0} disableGutters defaultExpanded={defaultExpanded} sx={{ "&:before": { display: "none" } }}>
      <AccordionSummary expandIcon={<ExpandMoreIcon />}>
        <Typography fontWeight={600}>{title}</Typography>
      </AccordionSummary>
      <AccordionDetails>
        <Typography variant="body2" color="text.secondary">
          {content || "No data"}
        </Typography>
      </AccordionDetails>
    </Accordion>
  );
}
