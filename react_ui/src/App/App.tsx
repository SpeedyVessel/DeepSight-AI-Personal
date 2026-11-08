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
  const [showHeatIncidents, setShowHeatIncidents] = useState(false);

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

  useEffect(() => {
    const loadPiracyHeatmap = async () => {
      //Calls frontend API helper
      const incidents = await globalThis.Endpoint.getPiracyIncidents();

      //Creates a new variable and says it should be an array of SeedHeatPoint objects
      const points: SeedHeatPoint[] = incidents
        //Starts filtering the incidents array to remove any incident that cannot be plotted on the map
        .filter(
          incident =>
            //Checks if the incident has a usable latitude and longitude
            Number.isFinite(Number(incident.latitude)) &&
            Number.isFinite(Number(incident.longitude))
        )
        //Turns all remaining piracy incidents into a new object
        .map(incident => {
          const threatWeights: Record<string, number> = {
            low: 0.20,
            moderate: 0.40,
            high: 0.65,
            critical: 0.85,
          };

          const violenceBonus: Record<string, number> = {
            none: 0.00,
            threatened: 0.05,
            minor: 0.10,
            serious: 0.15,
          };

          let weight =
            (threatWeights[incident.threat_level?.toLowerCase()] ?? 0.20) +
            (violenceBonus[incident.violence_level?.toLowerCase()] ?? 0);

          if (Number(incident.injuries) > 0) {
            weight += 0.05;
          }

          if (Number(incident.deaths) > 0) {
            weight += 0.10;
          }

          weight = Math.min(weight, 1.0);

          console.log(
            "Heatmap incident:",
            incident.threat_level,
            incident.violence_level,
            incident.injuries,
            incident.deaths,
            "weight:",
            weight
          );

          return {
            lon: Number(incident.longitude),
            lat: Number(incident.latitude),
            weight,
            name: "Piracy Incident",
          };
        });

      //Prints number of usable heatmap points to browser console
      console.log("Heatmap piracy points:", points.length);

      //Updates React state variable
      setHeatPoints(points);
    };

    loadPiracyHeatmap();
  }, []);
  //Creates the React state used to store all heatmap points
   const [heatPoints, setHeatPoints] = useState<SeedHeatPoint[]>([]);

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      {/* Main app container*/}
      <Box sx={{width: '100vw', height: '100vh', position: 'relative'}}>
        <Box sx={{position: 'absolute', inset: 0, zIndex: 0}}>
          <MapView
            showHeatIncidents={showHeatIncidents}
            seedHeatPoints={heatPoints}
          />
        </Box>
        
        <Overlay />
        <NavigationSidebar 
          showHeatIncidents={showHeatIncidents}
          setShowHeatIncidents={setShowHeatIncidents}
        />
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
