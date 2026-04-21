import { Button, Dialog, DialogActions, DialogContent, DialogTitle, TextField } from "@mui/material";
import { KeyboardEvent, useCallback, useState } from "react";

// Enum for which one of the buttons was clicked (or activated) by the user in a NewRouteDialogEvent.
export enum NewRouteDialogEventSource {
    Ok,
    Cancel
}

// Return type of a NewRouteDialogEvent.
export type NewRouteDialogErrorMessage = string;

// Props for NewRouteDialog.
export interface NewRouteDialogProps {
    // If source is 'Ok', routeName will be whatever the last input was, return a string to output an error message,
    // otherwise the dialog closes.
    // If source is 'Cancel', routeName is always undefined and will always close, regardless of whether you return
    // an error message.
    // This is basically an input validation callback.
    onAction: (source: NewRouteDialogEventSource, routeName?: string) => NewRouteDialogErrorMessage | void;
}

// Dialog for creating a new route in the route planner. Has a text input for the route name and 'OK' and 'Cancel' buttons.
export default function NewRouteDialog({onAction}: NewRouteDialogProps) {
    const [helperText, setHelperText] = useState("");
    const [error, setError] = useState(false);
    const [text, setText] = useState("");
    const [open, setOpen] = useState(true);

    // Callback for when the user clicks 'OK' or 'Cancel', or clicks outside the dialog or presses escape. 
    // If 'OK' is clicked, calls onAction with the current text and displays an error message if one is returned. 
    // Otherwise, just closes the dialog.
    const onSubmit = useCallback((source: NewRouteDialogEventSource | {}, reason?: "backdropClick" | "escapeKeyDown") => {
        if(source === NewRouteDialogEventSource.Cancel || reason === "backdropClick" || reason === "escapeKeyDown") {
            onAction(NewRouteDialogEventSource.Cancel); // Don't just forward `source`, since it could be the empty event object from Dialog
            return setOpen(false);
        }
        const cbResult = onAction(NewRouteDialogEventSource.Ok, text);
        if(cbResult) {
            setError(true);
            setHelperText(cbResult || "Enter a valid route name!");
        }
    }, [text]);

    // Helper to listen for enter key presses and submit the name.
    const sendIfEnterPressed = useCallback((event: KeyboardEvent) => {
        if(event.key === 'Enter') return onSubmit(NewRouteDialogEventSource.Ok);
    }, [onSubmit]);

    // AI-fix: keep the field controlled and force the label to shrink so typed text is not clipped.
    return (
        <Dialog open={open} onClose={onSubmit}>
            <DialogTitle>New Route</DialogTitle>
            <DialogContent>
                <TextField required 
                    placeholder="Enter a route name..." 
                    helperText={helperText} 
                    error={error} 
                    value={text}
                    onChange={(event) => { setText(event.target.value)}} 
                    autoFocus 
                    fullWidth
                    margin="dense"
                    slotProps={{inputLabel: {shrink: !!text}}}
                    label="Route Name"
                    onKeyUp={sendIfEnterPressed}/>
            </DialogContent>
            <DialogActions>
                <Button onClick={() => onSubmit(NewRouteDialogEventSource.Cancel)}>Cancel</Button>
                <Button onClick={() => onSubmit(NewRouteDialogEventSource.Ok)}>OK</Button>
            </DialogActions>
        </Dialog>
    )
}
