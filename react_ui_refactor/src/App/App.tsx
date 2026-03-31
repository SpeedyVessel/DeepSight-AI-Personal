import { Accordion, AccordionDetails, AccordionSummary, Box, Button, Checkbox, createTheme, CssBaseline, darken, FormControlLabel, FormGroup, lighten, ThemeProvider, Typography } from "@mui/material";
import Overlay from "../Overlay";
import Sidebar, { SidebarDirection } from "../MiscElements/Sidebar";
import { useState } from "react";
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { Check } from "@mui/icons-material";
import { NavigationSidebar } from "./NavigationSidebar";
import { ChatSidebar } from "./ChatSidebar";
import { AppContextProvider, useAppContext } from "./AppContext";
import { MapView } from "../Map";
import { InitializeAPI } from "../API";
import { NavigationDataStore } from "./NavigationSidebar/NavigationDataStore";
import { ChatDataStore } from "./ChatSidebar/ChatDataStore";
import { MapDataStore } from "../Map/MapDataStore";

const theme = createTheme({
  // force dark mode for now, since it contrasts better with the map.
  colorSchemes: {
    dark: true,
    light: false
  },

  components: {
    MuiAutocomplete: {
      defaultProps: { fullWidth: true }
    },
    // AI-generated hover style class
    MuiCssBaseline: {
      styleOverrides: theme => ({
         '.hover-auto': {
            transition: theme.transitions.create('background-color'),
            '&:hover': {
              backgroundColor: 
                theme.palette.mode === 'dark' 
                  ? lighten(theme.palette.background.paper, 0.1) // Lighten in Dark Mode
                  : darken(theme.palette.background.paper, 0.1), // Darken in Light Mode
              cursor: 'pointer',
            },
          }
      })
    }
  }
});

// API/DataStores must be initialized before rendering.
InitializeAPI();
NavigationDataStore.initialize();
ChatDataStore.initialize();
MapDataStore.initialize();

export default function App() {
  
  return (
    <ThemeProvider theme={theme}>
      <AppContextProvider>
        <CssBaseline />
        {/* Main app container*/}
        <Box sx={{width: '100vw', height: '100vh', position: 'relative'}}>
          <Box sx={{position: 'absolute', inset: 0, zIndex: 0}}>
            <MapView />
          </Box>
          <Overlay />
          <NavigationSidebar />
          <ChatSidebar />
        </Box>
      </AppContextProvider>
    </ThemeProvider>
  );
}


