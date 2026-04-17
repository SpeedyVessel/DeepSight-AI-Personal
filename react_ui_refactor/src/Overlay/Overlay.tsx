import { Box, Fab, IconButton, SxProps } from "@mui/material";
import MenuIcon from '@mui/icons-material/Menu';
import ChatIcon from "@mui/icons-material/Chat";
import OverlayInputFields from "./OverlayInputFields";
import { useAppContext } from "../App/AppContext";

const OverlayContainerStyle: SxProps = {
    width: '100vw',
    height: 'auto',
    zIndex: 1,
    backgroundColor: 'transparent',
    gridTemplateColumns: 'max-content 1fr max-content', // left and right buttons only take as much room as they need, center input takes the rest
    gap: 3,
    display: 'grid',
    padding: 3,
    position: 'fixed',
    alignItems: 'start',
    justifyItems: 'center',
};

// Component for the overlay that holds the MGRS and question input fields, as well as the buttons to open the navigation and chat sidebars. 
// This is fixed to the top of the screen and stretches across the width of the screen, but doesn't take up much vertical space.
export default function Overlay() {
    return (
        <Box id="overlay-container" sx={OverlayContainerStyle}>
            <Fab color="primary" id="overlay-open-nav-button" sx={{padding: '16px'}} onClick={() => AppState.Navigation.openSidebar()} title="Open Navigation Sidebar">
                <MenuIcon />
            </Fab>
            <Box sx={{ justifySelf: 'stretch' }}> {/* needed as a workaround to make the grid not vertically stretch buttons */}
                <OverlayInputFields />  
            </Box>
            <Fab color="primary" id="overlay-open-chat-button" sx={{padding: '16px'}} onClick={() => AppState.Chat.openSidebar()} title="Open Chat Sidebar">
                <ChatIcon />
            </Fab>
        </Box>
    );
}