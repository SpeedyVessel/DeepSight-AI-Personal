import { Autocomplete, Box, Button, Fab, FormHelperText, IconButton, InputAdornment, MenuItem, SxProps, TextField } from "@mui/material";
import MenuIcon from '@mui/icons-material/Menu';
import ChatIcon from "@mui/icons-material/Chat";
import { useCallback, useEffect, useMemo, useState, KeyboardEvent } from "react";
import { IsChatError } from "../ChatSidebar/ChatDataStore";
import { MarkerData } from "../types";
import { isValidMGRS } from "../../Helpers";
import { useDataStoreValue } from "../DataStore";
import * as mgrs from "mgrs";
import { GpsFixed } from "@mui/icons-material";


// TODO: Fix font color of input box labels.

type SearchMode = "mgrs" | "region";

const OverlayContainerStyle: SxProps = {
    width: '100vw',
    height: 'fit-content',
    zIndex: 1,
    backgroundColor: 'transparent',
    '& .MuiInputBase-input': {color: 'white',},

    // Buttons take as much space as their contents need, then question input takes up 
    // half of the remaining space, and the other two inputs split the remaining space after.
    // Note that the question/mgrs inputs have a FormHelperText that shows input errors,
    // and dummy divs are used to position them correctly in the grid.
    gridTemplateColumns: 'max-content 0.75fr 0.75fr 0.75fr 2fr max-content max-content',
    gap: "0 16px",
    display: 'grid',
    padding: "16px",
    position: 'fixed',
    alignItems: 'center',
};

// Object type that the Autocomplete uses for sources.
interface RouteOption {
    label: string;
    routeId: "default" | string;
}

const InvalidMRGSCoordinateErrorMessage: string = "Please enter a valid MGRS coordinate.";

enum QuestionInputError {
    None = "",
    TooShort = "Please enter input > 3 characters.",
    MissingCoords = "Please enter a valid MGRS coordinate before asking a question.",
    FailedToFindCreatedChat = "Internal error: Failed to find created chat!"
}

const DarkInputStyle: SxProps = {
    backgroundColor: "black",
    borderRadius: 1,
    padding: 0.5,

    "& .MuiInputBase-root": {
        backgroundColor: "black",
        color: "white",
    },

    "& .MuiInputBase-input": {
        color: "white",
    },

    "& .MuiInputLabel-root": {
        color: "lightgray",
    },

    "& .MuiInputLabel-root.Mui-focused": {
        color: "lightgray",
    },

    "& .MuiSvgIcon-root": {
        color: "white",
    },

    "& .MuiFilledInput-root:hover": {
        backgroundColor: "black",
    },

    "& .MuiFilledInput-root.Mui-focused": {
        backgroundColor: "black",
    },
};

const RouteAutocompleteStyle: SxProps = {
    ...DarkInputStyle,
    padding: 1,
};


// Component for the overlay that holds the MGRS and question input fields, as well as the buttons to open the navigation and chat sidebars
// and basic route selector. 
// This is fixed to the top of the screen and stretches across the width of the screen, but doesn't take up much vertical space.
export default function Overlay() {
    const [searchMode, setSearchMode] = useState<SearchMode>("mgrs");
    const [mgrsInputHasError, setMgrsInputHasError] = useState(false); // If we should show error message for MGRS input
    const [questionInputError, setQuestionInputError] = useState(QuestionInputError.None); // Error to show for the question input, if any.
    const [mgrsInputValue, setMgrsInputValue] = useState(""); // Value of the MGRS input field. Needed to fix MUI TextField bug with shrinking text and for validation.
    const [questionInputValue, setQuestionInputValue] = useState(""); // Value of the question input field. Needed to fix MUI TextField bug with shrinking text and for validation.
    
    // If clicking an existing marker/creating a marker populated the MGRS field, this is the ID of that marker.
    // This is used to determine whether we need to create a new marker when the user clicks 'Go', and also to update the 
    // MGRS field if the marker's MGRS changes for some reason. It should be cleared if the user manually edits the MGRS field, 
    // or if the marker it references is removed.
    const [mgrsInputMarkerId, setMgrsInputMarkerId] = useState<string>();

    const markers = useDataStoreValue('MapData', m => m.markers);
    const selectedMarker = useDataStoreValue('MapData', m => m.selectedMarkerId); // current marker that has a popup

    const routes = useDataStoreValue("Navigation", (state) => state.routes);
    const currentRouteIndex = useDataStoreValue("Navigation", (state) => state.openRouteIndex);
    const currentRouteId = currentRouteIndex >= 0 && currentRouteIndex < routes.length ? routes[currentRouteIndex].routeId : "default";

    // Options list and selected option for the route autocomplete. 'All' is always first.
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

    // Helper to pan to the MGRS coordinate in the input field, and optionally drop a marker.
    const panToInputMGRS = useCallback((_event?: unknown, dropMarker?: boolean, mgrsOverride?: string) => {
        const mgrsValue = (mgrsOverride ??mgrsInputValue.trim());
        setMgrsInputHasError(false);
        if(!isValidMGRS(mgrsValue)) {
            setMgrsInputHasError(true);
            return false;
        }
        const [lon, lat] = mgrs.toPoint(mgrsValue);
        // AI-detected bugfix: whether we should drop is fully determined by whether the field still resolves to a live marker.
        dropMarker ??= !mgrsInputMarkerId || !AppState.MapData.getMarker(mgrsInputMarkerId);

        console.log('Panning to MGRS:', mgrsValue, 'with coords:', lat, lon, 'dropMarker:', dropMarker);
        AppState.MapData.goTo({lat, lon});
        if(dropMarker) {
            if(!AppState.MapData.addMarker(lat, lon, AppState.Navigation.getActiveRouteId(), "", mgrsValue)) {
                console.error('Failed to add marker for MGRS coordinate:', mgrsValue);
                return false;
            }
        }
        return true;
    }, [mgrsInputValue, mgrsInputMarkerId]);

    const geocodeRegion = async (location: string): Promise<string | undefined> => {
        try {
            const startResponse = await fetch("/api/geocode", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ location })
            });

            if(!startResponse.ok) {
                console.error("Failed to start geocode request:");
                return undefined;
            }

            const startData = await startResponse.json();
            const requestId = startData.request_id;

            for(let attempt = 0; attempt < 30; attempt++){
                await new Promise(resolve => setTimeout(resolve, 1000));

                const resultResponse = await fetch(
                    `/api/geocode/${requestId}`
                );

                if(!resultResponse.ok) {
                    console.error("Failed to get geocode result:");
                    return undefined;
                }

                const resultData = await resultResponse.json();

                if(resultData.status === "DONE") {
                    return resultData.grid;
                }
            }

            console.error("Geocode request timed out");
            return undefined;
        } catch(error){
            console.error("Geocode request failed:", error);
            return undefined;
        }
    };
    // Validates input and takes action if valid. Called when the user clicks 'Go' or presses enter in either field.
    const onGoClicked = useCallback(async() => {
        let mgrsValue = mgrsInputValue.trim();
        const questionValue = questionInputValue.trim();
        console.log('Go clicked with MGRS:', mgrsValue, 'and question:', questionValue);
        // reset error state
        setMgrsInputHasError(false);
        setQuestionInputError(QuestionInputError.None); 

        if(searchMode === "region"){
            if(!mgrsValue){
                setMgrsInputHasError(true);
                return;
            }

            const geocodedGrid = await geocodeRegion(mgrsValue);
            
            if(!geocodedGrid){
                setMgrsInputHasError(true);
                return;
            }

            mgrsValue = geocodedGrid;

            setMgrsInputMarkerId(undefined);
        }

        // if neither are given, return
        if(!mgrsValue && !questionValue) return;

        // if we have a mgrs but not a question, just pan to the coords
        if(mgrsValue && !questionValue) {
            panToInputMGRS(undefined, true, mgrsValue);
            return;
        }

        // if we don't have a mgrs but have a question, indicate that we need some coords
        if(!mgrsValue && questionValue) {
            setQuestionInputError(QuestionInputError.MissingCoords);
            setMgrsInputHasError(true);
            return;
        }

        // now we implicitly have a mgrs and a question input, validate and take action
        if(questionValue.length < 3) {
            setQuestionInputError(QuestionInputError.TooShort);
            return;
        }

        if(!isValidMGRS(mgrsValue)) {
            setMgrsInputHasError(true);
            return;
        }

        // Pan to the MGRS coordinate, creating a marker if needed. We need to pan before creating the chat so that the marker data is available when we 
        // create the chat. We use an event to get the new marker data if one was created (since it's synchronous, adding events is akin to appending code after
        // the MapDataStore creates the marker). If one wasn't created, and the MGRS field was populated by clicking an existing marker, we'll use the 
        // existing marker data. If the MGRS field was populated by clicking a marker that has since been deleted, we recreate it (handled by a later effect).
        let markerData = mgrsInputMarkerId ? AppState.MapData.getMarker(mgrsInputMarkerId) : undefined;
        let createdMarkerData: MarkerData | undefined;
        const unregister = markerData ? undefined : AppState.MapData.onEvent('markerAdded', ({ marker }) => { createdMarkerData = marker; });
        
        // AI-detected bugfix: always create marker if we don't have valid marker data, and harden checks against stale state
        const panSuccess = panToInputMGRS(undefined, !markerData, mgrsValue);
        unregister?.();
        if(!panSuccess) {
            console.error('Failed to pan to MGRS coordinate on Go click:', mgrsValue);
            return;
        }

        // Try to assign the marker data to the created marker data, if one was created
        if(!markerData) {
            markerData = createdMarkerData;
        }

        // If we still don't have the marker data, then it's an error (missing marker/state sync mismatch)
        if(!markerData) {
            console.error('Failed to resolve marker data for chat after panning to MGRS coordinate.', { mgrs: mgrsValue, selectedMarker, mgrsInputMarkerId });
            return;
        }

        // Create the new chat and switch to it. This also sets the new chat as the sidebar focused chat.
        const newMessageResult = AppState.Chat.newChat(markerData, true, questionValue);
        AppState.Chat.openSidebar();
        if(newMessageResult instanceof Promise) {
            setQuestionInputValue("");
        }
        else if(IsChatError(newMessageResult)) {
            setQuestionInputError(QuestionInputError.FailedToFindCreatedChat);
        }
        
    }, [mgrsInputValue, questionInputValue, panToInputMGRS, selectedMarker, markers, searchMode]);

    // Helper to listen for enter key presses in either input field and trigger the same logic as clicking 'Go'.
    const sendIfEnterPressed = useCallback((event: KeyboardEvent) => {
        if(event.key === 'Enter') return onGoClicked();
    }, [onGoClicked]);

    const currentQuestionHasInputError = questionInputError !== QuestionInputError.None;

    // When the selected marker changes, update the MGRS input field to reflect the new marker's MGRS coordinate. 
    // This keeps the input field in sync with the selected marker, and allows the user to see the MGRS coordinate of a marker they click on.
    useEffect(() => {
        if(selectedMarker) {
            const markerData = markers.get(selectedMarker);
            if(markerData) {
                setMgrsInputValue(markerData.mgrs);
                setMgrsInputHasError(false);
                setMgrsInputMarkerId(markerData.id);
            }
        }
    }, [selectedMarker, markers])

    // When a marker is added, make sure it's reflected in the MGRS input field and make sure it's ID is tracked.
    useEffect(() => AppState.MapData.onEvent('markerAdded', ({ marker }) => {
        setMgrsInputValue(marker.mgrs);
        setMgrsInputHasError(false);
        setMgrsInputMarkerId(marker.id);
        setSearchMode("mgrs");
    }), []);

    // When a marker is removed, if it's the one referenced by the MGRS input field, unreference it so that a pan request/chat recreates it. 
    useEffect(() => {
        if(mgrsInputMarkerId && markers.has(mgrsInputMarkerId)){
            return;
        }
        const remainingMarkers = [...markers.values()];
        if(remainingMarkers.length === 0){
            setMgrsInputMarkerId(undefined);
            setMgrsInputValue("");
            setMgrsInputHasError(false);
            return;
        }
        const nextMarker = remainingMarkers[remainingMarkers.length - 1];

        setMgrsInputMarkerId(nextMarker.id);
        setMgrsInputValue(nextMarker.mgrs);
        setMgrsInputHasError(false);
        setSearchMode("mgrs");
    }, [markers, mgrsInputMarkerId]);
    // When a marker is focused in the route planner, update the MGRS input field to reflect the focused marker's MGRS coordinate. 
    // This allows the route planner to control the MGRS input field, which is useful since it doesn't change the selected marker 
    // and thus doesn't trigger the previous effect.
    useEffect(() => AppState.Navigation.onEvent('focusMarker', ({ markerId }) => {
        const marker = markers.get(markerId);
        if(!marker) {
            return;
        }

        setMgrsInputValue(marker.mgrs);
        setMgrsInputHasError(false);
        setMgrsInputMarkerId(marker.id);
    }), [markers]);

    return (
        <Box id="overlay-container" sx={OverlayContainerStyle}>
            <Fab color="primary" id="overlay-open-nav-button" sx={{padding: '16px'}} onClick={() => AppState.Navigation.openSidebar()} title="Open Navigation Sidebar">
                <MenuIcon />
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
            <TextField
                select
                variant="filled"
                label="Search Mode"
                value={searchMode}
                onChange={(e) => {
                    const mode = e.target.value as SearchMode;
                    setSearchMode(mode);
                    setMgrsInputValue("");
                    setMgrsInputMarkerId(undefined);
                    setMgrsInputHasError(false);
                }}
                sx={DarkInputStyle}
            >
                <MenuItem value="mgrs">MGRS Coordinate</MenuItem>
                <MenuItem value="region">Region / Location</MenuItem>
            </TextField>
            <TextField  autoComplete="off" 
                        variant="filled" 
                        label={searchMode === "mgrs" ? "MGRS Coordinate" : "Region / Location"} 
                        error={mgrsInputHasError}
                        sx={DarkInputStyle}
                        onKeyUp={sendIfEnterPressed}
                        value={mgrsInputValue}
                        onChange={(e) => { setMgrsInputValue(e.target.value); setMgrsInputMarkerId(undefined); setMgrsInputHasError(false); }}
                        slotProps={{
                            inputLabel: {shrink: !!mgrsInputValue}, 
                            input: {
                                    endAdornment: (
                                        <InputAdornment position="end">
                                            <IconButton size="small" edge="end" onClick={panToInputMGRS} title="Pan to coordinates and drop a marker if the coordinates weren't provided by a marker">
                                                <GpsFixed />
                                            </IconButton>
                                        </InputAdornment>
                                    )
                                }}}/>
            <TextField  autoComplete="off"
                        variant="filled" 
                        label="Ask a question about this location" 
                        error={currentQuestionHasInputError}
                        sx={DarkInputStyle}
                        onKeyUp={sendIfEnterPressed}
                        value={questionInputValue}
                        onChange={(e) => { setQuestionInputValue(e.target.value); setQuestionInputError(QuestionInputError.None); }}
                        slotProps={{inputLabel: {shrink: !!questionInputValue}}} />
            <Button variant="contained" color="primary" onClick={onGoClicked} sx={{justifySelf: 'center'}} title="Pan to coordinates, create a marker if the coordinates weren't provided by a marker, and make a new chat if a question was provided">Go</Button>
            <Fab color="primary" id="overlay-open-chat-button" sx={{padding: '16px'}} onClick={() => AppState.Chat.openSidebar()} title="Open Chat Sidebar">
                <ChatIcon />
            </Fab>
            <div/> {/*dummy divs for layout purposes*/}
            <div/>
            <FormHelperText error={mgrsInputHasError}>{mgrsInputHasError ? InvalidMRGSCoordinateErrorMessage : undefined}</FormHelperText>
            <FormHelperText error={currentQuestionHasInputError}>{currentQuestionHasInputError ? questionInputError : undefined}</FormHelperText>
        </Box>
    );
}