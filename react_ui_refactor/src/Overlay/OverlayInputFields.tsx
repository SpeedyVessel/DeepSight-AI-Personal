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
    const [mgrsShouldDropMarker, setMgrsShouldDropMarker] = useState(false);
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
        dropMarker ??= mgrsShouldDropMarker;

        console.log('Panning to MGRS:', mgrsValue, 'with coords:', lat, lon, 'dropMarker:', dropMarker);
        AppState.MapData.goTo({lat, lon});
        if(dropMarker) {
            if(!AppState.MapData.addMarker(lat, lon, AppState.Navigation.getActiveRouteId(), "", mgrsValue)) {
                console.error('Failed to add marker for MGRS coordinate:', mgrsValue);
                return false;
            }
            setMgrsShouldDropMarker(false);
        }
        return true;
    }, [mgrsInputValue, mgrsShouldDropMarker]);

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

        let markerData: MarkerData | undefined;
        const unregister = AppState.MapData.onEvent('markerAdded', ({ marker }) => { markerData = marker; });
        const panSuccess = panToInputMGRS();
        unregister();
        if(!panSuccess) {
            console.error('Failed to pan to MGRS coordinate on Go click:', mgrsValue);
            return;
        }

        if(!markerData) {
            if(!selectedMarker) {
                console.error('Failed to find marker data for new marker added after panning to MGRS coordinate. This should not happen. MGRS:', mgrsValue);
                return;
            }
            markerData = markers.get(selectedMarker);
            if(!markerData) {
                console.error('Failed to find marker data for selected marker after panning to MGRS coordinate. This should not happen. Selected marker id:', selectedMarker);
                return;
            }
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
                setMgrsShouldDropMarker(false);
            }
        }
    }, [selectedMarker, markers])

    useEffect(() => AppState.MapData.onEvent('markerAdded', ({ marker }) => {
        setMgrsInputValue(marker.mgrs);
        setMgrsInputHasError(false);
        setMgrsShouldDropMarker(false);
    }), []);

    useEffect(() => AppState.MapData.onEvent('markerRemoved', ({ marker }) => {
        if(marker.mgrs === mgrsInputValue) {
            setMgrsShouldDropMarker(true);
        }
    }), [mgrsInputValue])

    return (
        <Box sx={OverlayInputFieldsStyle}>
            <TextField  autoComplete="off" 
                        variant="filled" 
                        label="MGRS Coordinate" 
                        error={mgrsInputHasError}
                        sx={{backgroundColor: 'black', borderRadius: 1}}
                        onKeyUp={sendIfEnterPressed}
                        value={mgrsInputValue}
                        onChange={(e) => { setMgrsInputValue(e.target.value); setMgrsShouldDropMarker(true); setMgrsInputHasError(false); }}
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
