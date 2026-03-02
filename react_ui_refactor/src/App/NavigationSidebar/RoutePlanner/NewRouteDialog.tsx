import { Button, Dialog, DialogActions, DialogContent, DialogTitle, TextField } from "@mui/material";
import { useCallback, useRef, useState } from "react";

export enum NewRouteDialogEventSource {
    Ok,
    Cancel
}

export type NewRouteDialogErrorMessage = string;

export interface NewRouteDialogProps {
    // If event and routeName exist, then the user clicked OK and you should validate the input,
    // call event.PreventDefault() to stop the modal from closing, and return a string to override the
    // error text. If event and routeName don't exist, then the user clicked cancel and the modal
    // will close regardless.
    onAction: (source: NewRouteDialogEventSource, routeName?: string) => NewRouteDialogErrorMessage | void;
}

export default function NewRouteDialog({onAction}: NewRouteDialogProps) {
    const [helperText, setHelperText] = useState("");
    const [error, setError] = useState(false);
    const [text, setText] = useState("");
    const [open, setOpen] = useState(true);

    const onSubmit = useCallback((source: NewRouteDialogEventSource) => {
        if(source === NewRouteDialogEventSource.Cancel) {
            onAction(source);
            return setOpen(false);
        }
        const cbResult = onAction(source, text);
        if(cbResult) {
            setError(true);
            setHelperText(cbResult || "Enter a valid route name!");
        }
    }, [text]);

    return (
        <Dialog open={open} onClose={onSubmit}>
            <DialogTitle>New Route</DialogTitle>
            <DialogContent>
                <TextField required 
                    placeholder="Enter a route name..." 
                    helperText={helperText} 
                    error={error} 
                    onChange={(event) => { setText(event.target.value)}} 
                    autoFocus 
                    label="Route Name"/>
            </DialogContent>
            <DialogActions>
                <Button onClick={() => onSubmit(NewRouteDialogEventSource.Cancel)}>Cancel</Button>
                <Button onClick={() => onSubmit(NewRouteDialogEventSource.Ok)}>OK</Button>
            </DialogActions>
        </Dialog>
    )
}