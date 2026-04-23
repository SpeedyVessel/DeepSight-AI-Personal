import { Close } from "@mui/icons-material";
import { IconButton, Snackbar, SnackbarCloseReason } from "@mui/material";
import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import { MarkdownAllowedElements } from "../ChatSidebar/ChatView";

// Onboarding message shown to users when they first open the page.
const OnboardingMessage = `## Welcome to DeepSight AI!
* Left-click on the map to add a marker.
* Left-click a marker to open information about the marker's location.
* Right-click a marker to remove it.
* The MGRS input is populated by the last marker to be created or opened.
    - Asking a question in the question input about that MGRS will create a new chat about that coordinate.
* Open the left sidebar to add a new route.
    - When a route is selected, left clicking the map adds that location to the route.
    - You can use the dropdown below the button that opens the left sidebar to quickly switch between routes.
    - Click the 'evaluate' button to evaluate the route for weather and piracy information.
* Open the right sidebar to view all chats for markers and routes.
* Double-click a chat, route, or marker name to rename it.
`

// Renders the above OnboardingMessage as a Snackbar in Markdown.
export function OnboardingSnackbar() {
    const [open, setOpen] = useState(true);

    // Handles when the user closes the snackbar.
    const handleClose = (_event?: React.SyntheticEvent | Event, reason?: SnackbarCloseReason) => {
        if(reason === 'clickaway' || reason === 'escapeKeyDown') return;
        setOpen(false);
    }

    // Listens for when the user presses the question mark FAB to open the onboarding message.
    useEffect(() => {
        const listener = () => setOpen(true);
        window.addEventListener('requestOnboardingOpen', listener)
        return () => window.removeEventListener('requestOnboardingOpen', listener);
    }, [])

    return (
        <Snackbar   message={<Markdown allowedElements={MarkdownAllowedElements}>{OnboardingMessage}</Markdown>} 
                    action={<IconButton onClick={handleClose} size="small" color="inherit" title="Close"><Close/></IconButton>} 
                    open={open} 
                    onClose={handleClose}
                    id="onboarding-snackbar"/>
    )
}