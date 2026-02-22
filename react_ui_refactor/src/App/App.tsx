import { Accordion, AccordionDetails, AccordionSummary, Box, Button, Checkbox, createTheme, CssBaseline, FormControlLabel, FormGroup, ThemeProvider, Typography } from "@mui/material";
import Overlay from "../Overlay";
import Sidebar, { SidebarDirection } from "../MiscElements/Sidebar";
import { useState } from "react";
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { Check } from "@mui/icons-material";

const theme = createTheme({
  // use system color scheme
  colorSchemes: {
    dark: true,
    light: true
  },

  components: {
    MuiAutocomplete: {
      defaultProps: { fullWidth: true }
    },
    MuiDivider: {
      styleOverrides: {

      }
    }
  }
});

export default function App() {
  const [navSidebarOpen, setNavSidebarOpen] = useState(false);
  const [chatSidebarOpen, setChatSidebarOpen] = useState(false);

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      {/* Main app container*/}
      <Box sx={{width: '100vw', height: '100vh'}}>
        {/* Map would go here at zIndex = 0, width/height = viewport width/height*/}
        <Overlay onOpenNavRequested={() => setNavSidebarOpen(true)} onOpenChatRequested={() => setChatSidebarOpen(true)}/>
        <Sidebar open={navSidebarOpen} onCloseRequested={() => setNavSidebarOpen(false)} title="Settings" sx={{backgroundColor: 'tomato'}}>
          <Box sx={{minWidth: '400px'}}>
            <Accordion disableGutters>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Typography component="span">Overlays</Typography>
              </AccordionSummary>
              <AccordionDetails>
                <FormGroup>
                  <FormControlLabel control={<Checkbox />} label="Grid" />
                  <FormControlLabel control={<Checkbox />} label="Weather" />
                  <FormControlLabel control={<Checkbox />} label="Risk" />
                </FormGroup>
              </AccordionDetails>
            </Accordion>
            <Accordion disableGutters>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Typography component="span">Route Planning</Typography>
              </AccordionSummary>
              <AccordionDetails>
              </AccordionDetails>
            </Accordion>
            <Accordion disableGutters>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Typography component="span">Account</Typography>
              </AccordionSummary>
              <AccordionDetails>
              </AccordionDetails>
            </Accordion>
          </Box>
        </Sidebar>
        <Sidebar open={chatSidebarOpen} onCloseRequested={() => setChatSidebarOpen(false)} title="Chat" from={SidebarDirection.Right} sx={{backgroundColor: 'lightblue', minWidth: '300px'}}>
          <Typography>Chat Goes Here</Typography>
        </Sidebar>
      </Box>
    </ThemeProvider>
  );
}
