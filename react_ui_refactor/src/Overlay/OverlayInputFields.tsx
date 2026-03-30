import { Box, Button, FormHelperText, SxProps, TextField } from "@mui/material";
import { useState, useRef, useCallback, KeyboardEvent, useEffect } from 'react';
import { isValidMGRS } from "../Helpers";
import { useAppContext } from "../App/AppContext";
import { ChatFailedEvent, ChatMessageSource, NewChatEvent } from "../App";
import { IsChatError } from "../App/ChatSidebar/ChatDataStore";
import { useDataStoreValue } from "../App/DataStore";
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
    const mgrsInputRef = useRef<HTMLInputElement>(null);
    const questionInputRef = useRef<HTMLInputElement>(null);
    const markers = useDataStoreValue('MapData', m => m.markers);
    const selectedMarker = useDataStoreValue('MapData', m => m.selectedMarkerId);

    const onGoClicked = useCallback(() => {
        const mgrsValue = mgrsInputRef.current?.value || '';
        const questionValue = questionInputRef.current?.value || '';
        console.log('Go clicked with MGRS:', mgrsValue, 'and question:', questionValue);
        // reset error state
        setMgrsInputHasError(false);
        setQuestionInputError(QuestionInputError.None); 

        // if neither are given, return
        if(!mgrsValue && !questionValue) return;

        // if we have a mgrs but not a question, just pan to the coords
        if(mgrsValue && !questionValue) {
            if(!isValidMGRS(mgrsValue)) { // there might be room for optimization with the isValidMGRS and parseMGRSParts usages
                setMgrsInputHasError(true);
                return;
            }

            // TODO pan to mgrs value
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

        // TODO pan to mgrs value/created marker
        // todo use newMarker or whatever map api instead of inlining a non-rendered marker
        AppState.Chat.newChat({id: crypto.randomUUID(), mgrs: mgrsValue, timestamp: Date.now(), lat: 0, lon: 0, ownerRouteId: 'default'}, true);
        const chat = AppState.Chat.getSidebarFocusedChat();
        if(!chat) {
            return setQuestionInputError(QuestionInputError.FailedToFindCreatedChat);
        }
        const newMessageResult = AppState.Chat.newChatMessage(chat.id, questionValue, ChatMessageSource.User);
        if(newMessageResult instanceof Promise) {
            if(questionInputRef.current) questionInputRef.current.value = "";
        }
        else if(IsChatError(newMessageResult)) {
            setQuestionInputError(QuestionInputError.FailedToFindCreatedChat);
        }
        
    }, []);

    const sendIfEnterPressed = useCallback((event: KeyboardEvent) => {
        if(event.key === 'Enter') return onGoClicked();
    }, [onGoClicked]);

    const currentQuestionHasInputError = questionInputError !== QuestionInputError.None;

    useEffect(() => {
        if(selectedMarker) {
            const markerData = markers.get(selectedMarker);
            if(markerData) {
                const mgrsString = markerData.mgrs;
                if(mgrsInputRef.current) mgrsInputRef.current.value = mgrsString;
            }
        }
    }, [selectedMarker, markers])

    return (
        <Box sx={OverlayInputFieldsStyle}>
            <TextField  inputRef={mgrsInputRef} 
                        autoComplete="off" 
                        variant="filled" 
                        label="MGRS Coordinate" 
                        error={mgrsInputHasError}
                        sx={{backgroundColor: 'black', borderRadius: 1}}
                        onKeyUp={sendIfEnterPressed} />
            <TextField  inputRef={questionInputRef} 
                        autoComplete="off" 
                        variant="filled" 
                        label="Ask a question about this location" 
                        error={currentQuestionHasInputError}
                        sx={{backgroundColor: 'black', borderRadius: 1}}
                        onKeyUp={sendIfEnterPressed} />
            <Button variant="contained" color="primary" onClick={onGoClicked} sx={{justifySelf: 'center'}}>Go</Button>
            <FormHelperText error={mgrsInputHasError}>{mgrsInputHasError ? InvalidMRGSCoordinateErrorMessage : undefined}</FormHelperText>
            <FormHelperText error={currentQuestionHasInputError}>{currentQuestionHasInputError ? questionInputError : undefined}</FormHelperText>
        </Box>
    );
}