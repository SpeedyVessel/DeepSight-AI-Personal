import { Box, Button, FormHelperText, IconButton, InputAdornment, SxProps, TextField } from "@mui/material";
import { useState, useCallback, KeyboardEvent, useEffect } from 'react';
import { isValidMGRS } from "../Helpers";
import { ChatMessageSource, MarkerData } from "../App";
import { IsChatError } from "../App/ChatSidebar/ChatDataStore";
import { useDataStoreValue } from "../App/DataStore";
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

export default function OverlayInputFields() {
    const [mgrsInputHasError, setMgrsInputHasError] = useState(false);        // we can build validators/use enums if validation gets more complex
    const [questionInputError, setQuestionInputError] = useState(QuestionInputError.None);
    const [mgrsInputValue, setMgrsInputValue] = useState("");
    const [questionInputValue, setQuestionInputValue] = useState("");
    const [mgrsInputMarkerId, setMgrsInputMarkerId] = useState<string>();
    const markers = useDataStoreValue('MapData', m => m.markers);
    const selectedMarker = useDataStoreValue('MapData', m => m.selectedMarkerId);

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

        if(!markerData) {
            markerData = createdMarkerData;
        }

        if(!markerData && selectedMarker) {
            markerData = AppState.MapData.getMarker(selectedMarker);
        }

        if(!markerData) {
            console.error('Failed to resolve marker data for chat after panning to MGRS coordinate.', { mgrs: mgrsValue, selectedMarker, mgrsInputMarkerId });
            return;
        }

        if(!AppState.MapData.getMarker(markerData.id)) {
            console.error('Resolved marker data for chat no longer exists in store after panning to MGRS coordinate.', { mgrs: mgrsValue, markerId: markerData.id });
            return;
        }

        AppState.Chat.newChat(markerData, true);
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

    const sendIfEnterPressed = useCallback((event: KeyboardEvent) => {
        if(event.key === 'Enter') return onGoClicked();
    }, [onGoClicked]);

    const currentQuestionHasInputError = questionInputError !== QuestionInputError.None;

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

    useEffect(() => AppState.MapData.onEvent('markerAdded', ({ marker }) => {
        setMgrsInputValue(marker.mgrs);
        setMgrsInputHasError(false);
        setMgrsInputMarkerId(marker.id);
    }), []);

    useEffect(() => AppState.MapData.onEvent('markerRemoved', ({ marker }) => {
        if(marker.id === mgrsInputMarkerId) {
            setMgrsInputMarkerId(undefined);
        }
    }), [mgrsInputMarkerId])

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
                                            <IconButton size="small" edge="end" onClick={panToInputMGRS}>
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
            <Button variant="contained" color="primary" onClick={onGoClicked} sx={{justifySelf: 'center'}}>Go</Button>
            <FormHelperText error={mgrsInputHasError}>{mgrsInputHasError ? InvalidMRGSCoordinateErrorMessage : undefined}</FormHelperText>
            <FormHelperText error={currentQuestionHasInputError}>{currentQuestionHasInputError ? questionInputError : undefined}</FormHelperText>
        </Box>
    );
}
