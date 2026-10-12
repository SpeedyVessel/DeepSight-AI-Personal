import { Box, createTheme, CssBaseline, darken, lighten, ThemeProvider } from "@mui/material";
import Overlay from "./Overlay";
import { NavigationSidebar } from "./NavigationSidebar";
import { ChatSidebar } from "./ChatSidebar";
import { MapView } from "./Map";
import { InitializeAPI } from "../API";
import { NavigationDataStore } from "./NavigationSidebar/NavigationDataStore";
import { ChatDataStore } from "./ChatSidebar/ChatDataStore";
import { MapDataStore } from "./Map/MapDataStore";
import { OnboardingSnackbar } from "./Onboarding/OnboardingSnackbar";
import { useEffect, useState } from "react";
import { FormControlLabel, Switch } from "@mui/material";
import { OnboardingFAB } from "./Onboarding/OnboardingFAB";
import type { SeedHeatPoint } from "./Map/types";

// The app theme (forced to dark because it contrasts better with the map).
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

// The main App component (React entry point).
export default function App() {
  const [showHeatIncidents, setShowHeatIncidents] = useState(true);

  // Global effect: removes chats associated with a marker when that marker is removed.
  useEffect(() => AppState.MapData.onEvent('markerRemoved', ({marker}) => {
      const affectedChats = AppState.Chat.getChatsForMarker(marker);
      affectedChats.forEach(c => AppState.Chat.removeChat(c.id));
  }), []);

  //AI-Generated fix/Global effect: removes chats associated with a route when that route is removed.
  useEffect(() => AppState.Navigation.onEvent('removeRoute', ({routeId}) => {
      const affectedChats = AppState.Chat.getChats().filter(c => c.isForRoute && c.linkedId === routeId);
      affectedChats.forEach(c => AppState.Chat.removeChat(c.id));
  }), []);
  //test points for heatmap
  // const testHeatPoints: SeedHeatPoint[] = [
  //   { lon: -73.9857, lat: 40.7484, weight: 1, name: "Test point 1" },
  //   { lon: -73.9772, lat: 40.7527, weight: 0.8, name: "Test point 2" },
  //   { lon: -73.9903, lat: 40.7411, weight: 0.6, name: "Test point 3" },
  // ];

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      {/* Main app container*/}
      <Box sx={{width: '100vw', height: '100vh', position: 'relative'}}>
        <Box sx={{position: 'absolute', inset: 0, zIndex: 0}}>
          <MapView showHeatIncidents={showHeatIncidents} seedHeatPoints={testHeatPoints}/>
        </Box>
        <Box sx={{ position: "absolute", top: 16, right: 16, zIndex: 10 }}>
          <FormControlLabel
            control={
              <Switch
                checked={showHeatIncidents}
                onChange={(event) => setShowHeatIncidents(event.target.checked)}
              />
            }
            label="Show heatmap"
          />
        </Box>
        <Overlay />
        <NavigationSidebar />
        <ChatSidebar />
        <OnboardingSnackbar/>
        <OnboardingFAB/>
      </Box>
    </ThemeProvider>
  );
}   

{//old mapview code, just in case we need to revert back to it.
  /* <Box sx={{position: 'absolute', inset: 0, zIndex: 0}}>
          <MapView />
        </Box> */}
