import { Box, createTheme, CssBaseline, ThemeProvider } from "@mui/material";
import React from "react";
import Overlay from "./Overlay";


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
  }
});

export default function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      {/* Main app container*/}
      <Box sx={{width: '100vw', height: '100vh'}}>
        {/* Map would go here at zIndex = 0, width/height = viewport width/height*/}
        <Overlay />
      </Box>
    </ThemeProvider>
  );
}
