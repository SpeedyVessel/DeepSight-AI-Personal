import { Button, Dialog, DialogActions, DialogContent, DialogTitle, TextField } from "@mui/material";
import { KeyboardEvent, useCallback, useRef, useState } from "react";

export enum NewRouteDialogEventSource {
    Ok,
    Cancel
}

export type NewRouteDialogErrorMessage = string;

export interface NewRouteDialogProps {
    // If source is 'Ok', routeName will be whatever the last input was, return a string to output an error message,
    // otherwise the dialog closes.
    // If source is 'Cancel', routeName is always undefined and will always close, regardless of whether you return
    // an error message.
    onAction: (source: NewRouteDialogEventSource, routeName?: string) => NewRouteDialogErrorMessage | void;
}

// Dialog for creating a new route in the route planner. Has a text input for the route name and 'OK' and 'Cancel' buttons.
export default function NewRouteDialog({onAction}: NewRouteDialogProps) {
    const [helperText, setHelperText] = useState("");
    const [error, setError] = useState(false);
    const [text, setText] = useState("");
    const [open, setOpen] = useState(true);

    const onSubmit = useCallback((source: NewRouteDialogEventSource | {}, reason?: "backdropClick" | "escapeKeyDown") => {
        if(source === NewRouteDialogEventSource.Cancel || reason === "backdropClick" || reason === "escapeKeyDown") {
            onAction(NewRouteDialogEventSource.Cancel);
            return setOpen(false);
        }
        const cbResult = onAction(NewRouteDialogEventSource.Ok, text);
        if(cbResult) {
            setError(true);
            setHelperText(cbResult || "Enter a valid route name!");
        }
    }, [text]);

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
