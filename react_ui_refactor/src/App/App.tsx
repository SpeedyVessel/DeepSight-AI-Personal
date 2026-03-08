import { Accordion, AccordionDetails, AccordionSummary, Box, Button, Checkbox, createTheme, CssBaseline, FormControlLabel, FormGroup, ThemeProvider, Typography } from "@mui/material";
import Overlay from "../Overlay";
import Sidebar, { SidebarDirection } from "../MiscElements/Sidebar";
import { useState } from "react";
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { Check } from "@mui/icons-material";
import { NavigationSidebar } from "./NavigationSidebar";
import { ChatSidebar } from "./ChatSidebar";
import { AppContextProvider, useAppContext } from "./AppContext";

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
  return (
    <ThemeProvider theme={theme}>
      <AppContextProvider>
        <CssBaseline />
        {/* Main app container*/}
        <Box sx={{width: '100vw', height: '100vh'}}>
          {/* Map would go here at zIndex = 0, width/height = viewport width/height*/}
          <Overlay />
          <NavigationSidebar />
          <ChatSidebar />
        </Box>
      </AppContextProvider>
    </ThemeProvider>
  );
}
