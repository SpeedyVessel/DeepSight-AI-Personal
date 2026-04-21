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
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      {/* Main app container*/}
      <Box sx={{width: '100vw', height: '100vh', position: 'relative'}}>
        <Box sx={{position: 'absolute', inset: 0, zIndex: 0}}>
          <MapView />
        </Box>
        <Overlay />
        <NavigationSidebar />
        <ChatSidebar />
        <OnboardingSnackbar/>
      </Box>
    </ThemeProvider>
  );
}