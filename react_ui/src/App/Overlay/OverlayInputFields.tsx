import { Box, Button, FormHelperText, IconButton, InputAdornment, SxProps, TextField } from "@mui/material";
import { useState, useCallback, KeyboardEvent, useEffect } from 'react';
import { isValidMGRS } from "../../Helpers";
import { ChatMessageSource, MarkerData } from "..";
import { IsChatError } from "../ChatSidebar/ChatDataStore";
import { useDataStoreValue } from "../DataStore";
import { GpsFixed } from "@mui/icons-material";
import * as mgrs from "mgrs";

const OverlayInputFieldsStyle: SxProps = {
    display: 'grid',
    gridTemplateColumns: '1fr 1.5fr max-content', // go button is as large as it needs, question input is 1.5x as large as MGRS input
    gap: "0 24px",
    alignItems: 'center',
};

const InvalidMRGSCoordinateErrorMessage: string = "Please enter a valid MGRS coordinate.";

enum QuestionInputError {
    None = "",
    TooShort = "Please enter input > 3 characters.",
    MissingCoords = "Please enter a valid MGRS coordinate before asking a question.",
    FailedToFindCreatedChat = "Internal error: Failed to find created chat!"
}

// Renders the input fields in the overlay (mgrs, question, and go button)
export default function OverlayInputFields() {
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
    const selectedMarker = useDataStoreValue('MapData', m => m.selectedMarkerId);

    // Helper to pan to the MGRS coordinate in the input field, and optionally drop a marker.
    const panToInputMGRS = useCallback((_event?: any, dropMarker?: boolean) => {
        setMgrsInputHasError(false);
        const mgrsValue = mgrsInputValue.trim();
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

    // Validates input and takes action if valid. Called when the user clicks 'Go' or presses enter in either field.
    const onGoClicked = useCallback(() => {
        const mgrsValue = mgrsInputValue.trim();
        const questionValue = questionInputValue.trim();
        console.log('Go clicked with MGRS:', mgrsValue, 'and question:', questionValue);
        // reset error state
        setMgrsInputHasError(false);
        setQuestionInputError(QuestionInputError.None); 

        // if neither are given, return
        if(!mgrsValue && !questionValue) return;

        // if we have a mgrs but not a question, just pan to the coords
        if(mgrsValue && !questionValue) {
            panToInputMGRS();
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
        const panSuccess = panToInputMGRS(undefined, !markerData);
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
        // newChat never fails.
        AppState.Chat.newChat(markerData, true, true);
        const chat = AppState.Chat.getSidebarFocusedChat();
        if(!chat) {
            return setQuestionInputError(QuestionInputError.FailedToFindCreatedChat);
        }
        const newMessageResult = AppState.Chat.newChatMessage(chat.id, questionValue, ChatMessageSource.User);
        if(newMessageResult instanceof Promise) {
            setQuestionInputValue("");
        }
        else if(IsChatError(newMessageResult)) {
            setQuestionInputError(QuestionInputError.FailedToFindCreatedChat);
        }
        
    }, [mgrsInputValue, questionInputValue, panToInputMGRS, selectedMarker, markers]);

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
    }), []);

    // When a marker is removed, if it's the one referenced by the MGRS input field, unreference it so that a pan request/chat recreates it. 
    useEffect(() => AppState.MapData.onEvent('markerRemoved', ({ marker }) => {
        if(marker.id === mgrsInputMarkerId) {
            setMgrsInputMarkerId(undefined);
        }
    }), [mgrsInputMarkerId])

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
        <Box sx={OverlayInputFieldsStyle}>
            <TextField  autoComplete="off" 
                        variant="filled" 
                        label="MGRS Coordinate" 
                        error={mgrsInputHasError}
                        sx={{backgroundColor: 'black', borderRadius: 1}}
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
                        sx={{backgroundColor: 'black', borderRadius: 1}}
                        onKeyUp={sendIfEnterPressed}
                        value={questionInputValue}
                        onChange={(e) => { setQuestionInputValue(e.target.value); setQuestionInputError(QuestionInputError.None); }}
                        slotProps={{inputLabel: {shrink: !!questionInputValue}}} />
            <Button variant="contained" color="primary" onClick={onGoClicked} sx={{justifySelf: 'center'}} title="Pan to coordinates, create a marker if the coordinates weren't provided by a marker, and make a new chat if a question was provided">Go</Button>
            <FormHelperText error={mgrsInputHasError}>{mgrsInputHasError ? InvalidMRGSCoordinateErrorMessage : undefined}</FormHelperText>
            <FormHelperText error={currentQuestionHasInputError}>{currentQuestionHasInputError ? questionInputError : undefined}</FormHelperText>
        </Box>
    );
}
