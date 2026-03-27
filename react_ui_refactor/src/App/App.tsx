import { Accordion, AccordionDetails, AccordionSummary, Box, Button, Checkbox, createTheme, CssBaseline, FormControlLabel, FormGroup, ThemeProvider, Typography } from "@mui/material";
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
  // use system color scheme
  colorSchemes: {
    dark: true,
    light: false
  },

  components: {
    MuiAutocomplete: {
      defaultProps: { fullWidth: true }
    }
  }
});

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


