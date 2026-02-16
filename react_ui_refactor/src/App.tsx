import { Box, Button, createTheme, CssBaseline, ThemeProvider } from "@mui/material";
import Overlay from "./Overlay";
import Sidebar, { SidebarDirection } from "./MiscElements/Sidebar";
import { useState } from "react";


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
  const [leftSidebarOpen, setLeftSidebarOpen] = useState(false);

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      {/* Main app container*/}
      <Box sx={{width: '100vw', height: '100vh'}}>
        {/* Map would go here at zIndex = 0, width/height = viewport width/height*/}
        <Overlay onOpenNavRequested={() => setLeftSidebarOpen(true)} />
        <Sidebar open={leftSidebarOpen} onCloseRequested={() => setLeftSidebarOpen(false)} title="Settings" sx={{backgroundColor: 'tomato'}}>
          <Box>
            <Button variant="contained" color="primary" sx={{width: '400px'}}>Test Button</Button>
          </Box>
        </Sidebar>
      </Box>
    </ThemeProvider>
  );
}
