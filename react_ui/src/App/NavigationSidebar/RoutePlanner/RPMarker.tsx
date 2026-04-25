import { Box, IconButton, SxProps } from "@mui/material";
import { Delete, GpsFixed } from "@mui/icons-material";
import { MarkerData } from "../../types";
import { useCallback } from "react";
import { EditableTypography } from "../../../MiscElements";

// Props for RPMarker.
export interface RPMarkerProps {
    // The marker data for the marker this entry in the route planner.
    readonly marker: MarkerData;

    // Callback invoked when the user requests the removal of the marker.
    onRequestRemove: (marker: Readonly<MarkerData>) => void;
}

const ContainerStyle: SxProps = {display: 'flex', gap: 1, alignItems: 'center', flexDirection: 'row', width: '100%', minWidth: 0}
const TextStyle: SxProps = { flex: '0 0 auto', textOverflow: 'ellipsis' }
const BtnContainerStyle: SxProps = {display: 'flex', gap: 2, flexDirection: 'row', flexGrow: 1, justifyContent: 'flex-end', minWidth: 0}
const BtnStyle: SxProps = { flex: '0 1 auto' }

// Component for rendering a marker's information within a route in the route planner. 
// Shows the marker's name (or MGRS if no name is set) and has buttons to pan to the marker on the map and to remove the marker from the route.
export default function RPMarker({marker, onRequestRemove}: RPMarkerProps) {
    // Invoked when the user wants to pan to the marker.
    const onPan = useCallback(() => AppState.Navigation.panToMarker(marker), [marker]);

    // Invoked when the user wants to rename the marker.
    const onNameChange = useCallback((newName: string) => {
        if(!AppState.MapData.setMarkerName(marker.id, newName)) {
            console.error("Failed to set marker name to " + newName);
        } 
    }, [marker.id]);

    return (
        <Box sx={ContainerStyle}>
            <EditableTypography variant="subtitle1" sx={TextStyle} onTextChange={onNameChange}>
                {marker.name || marker.mgrs}
            </EditableTypography>
            <Box sx={BtnContainerStyle}>
                <IconButton size="small" sx={BtnStyle} onClick={onPan} title="Pan to marker">
                    <GpsFixed />
                </IconButton>
                <IconButton size="small" sx={BtnStyle} onClick={() => onRequestRemove(marker)} title="Remove marker from route">
                    <Delete />
                </IconButton>
            </Box>
        </Box>
    )
}