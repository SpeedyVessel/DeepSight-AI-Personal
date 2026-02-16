import { Box, IconButton, SxProps } from "@mui/material";
import MenuIcon from '@mui/icons-material/Menu';
import ChatIcon from "@mui/icons-material/Chat";
import OverlayInputFields from "./OverlayInputFields";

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

export interface OverlayProps {
    onOpenNavRequested?: () => void;
    onOpenChatRequested?: () => void;
}

export default function Overlay({ onOpenNavRequested, onOpenChatRequested }: OverlayProps) {
    return (
        <Box id="overlay-container" sx={OverlayContainerStyle}>
            <IconButton id="overlay-open-nav-button" sx={{padding: '16px'}} onClick={onOpenNavRequested}>
                <MenuIcon />
            </IconButton>
            <Box sx={{ justifySelf: 'stretch' }}> {/* needed as a workaround to make the grid not vertically stretch buttons */}
                <OverlayInputFields />  
            </Box>
            <IconButton id="overlay-open-chat-button" sx={{padding: '16px'}} onClick={onOpenChatRequested}>
                <ChatIcon />
            </IconButton>
        </Box>
    );
}