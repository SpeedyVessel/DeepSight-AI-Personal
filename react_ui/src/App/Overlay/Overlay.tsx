import { Autocomplete, Box, Fab, IconButton, SxProps, TextField } from "@mui/material";
import MenuIcon from '@mui/icons-material/Menu';
import ChatIcon from "@mui/icons-material/Chat";
import OverlayInputFields from "./OverlayInputFields";
import { useDataStoreValue } from "../DataStore";
import { useCallback, useMemo } from "react";

// Object type that the Autocomplete uses for sources.
interface RouteOption {
    label: string;
    routeId: "default" | string;
}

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

const RouteAutocompleteStyle: SxProps = {
    gridColumn: '1 / -1', 
    justifySelf: 'start', 
    width: '12em', 
    backgroundColor: 'black', 
    borderRadius: 1, 
    padding: 1
};

// Component for the overlay that holds the MGRS and question input fields, as well as the buttons to open the navigation and chat sidebars
// and basic route selector. 
// This is fixed to the top of the screen and stretches across the width of the screen, but doesn't take up much vertical space.
export default function Overlay() {
    const routes = useDataStoreValue("Navigation", (state) => state.routes);
    const currentRouteIndex = useDataStoreValue("Navigation", (state) => state.openRouteIndex);
    const currentRouteId = currentRouteIndex >= 0 && currentRouteIndex < routes.length ? routes[currentRouteIndex].routeId : "default";

    const options = useMemo<RouteOption[]>(() => [{label: "All", routeId: "default"}, ...routes.map(route => ({label: route.routeName, routeId: route.routeId}))], [routes]);
    const currentOption = options.find(option => option.routeId === currentRouteId) ?? options[0];

    // AI-generated fix: provide a filter function for the route autocomplete
    const filterRouteOptions = useCallback((routeOptions: RouteOption[], state: { inputValue: string }) => {
        const normalizedInput = state.inputValue.trim().toLowerCase();
        if(!normalizedInput || normalizedInput === currentOption.label.toLowerCase()) {
            return routeOptions;
        }

        return routeOptions.filter(option => option.label.toLowerCase().includes(normalizedInput));
    }, [currentOption.label]);
    
    // Changes the active route when the user selects a different option in the route selector.
    const onOptionChange = useCallback((_e: any, value: RouteOption | null) => {
        return AppState.Navigation.setActiveRoute(value?.routeId ?? 'default');
    }, []);
    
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
            <Autocomplete   disablePortal
                            disableClearable
                            options={options} 
                            filterOptions={filterRouteOptions}
                            isOptionEqualToValue={(option, value) => option.routeId === value.routeId}
                            onChange={onOptionChange} 
                            value={currentOption} 
                            renderInput={params => <TextField {...params} variant="standard" label="Select Route"/>}
                            sx={RouteAutocompleteStyle}/>
        </Box>
    );
}