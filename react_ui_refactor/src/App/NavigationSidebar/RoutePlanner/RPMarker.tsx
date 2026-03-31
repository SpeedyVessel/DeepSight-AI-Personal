import { Box, IconButton, SxProps, Typography } from "@mui/material";
import { Delete, GpsFixed } from "@mui/icons-material";
import { MarkerData } from "../../types";
import { useCallback, useEffect, useRef, useState } from "react";
import { EditableTypography } from "../../../MiscElements";

export interface RPMarkerProps {
    readonly marker: MarkerData;
    onRequestRemove: (marker: Readonly<MarkerData>) => void;
}

const ContainerStyle: SxProps = {display: 'flex', gap: '2px', alignItems: 'center', flexDirection: 'row', width: '100%'}
const TextStyle: SxProps = { flex: '1 0 0', textOverflow: 'ellipsis' }
const BtnStyle: SxProps = { flex: '0 1 auto' }

// Component for rendering a marker's information within a route in the route planner. 
// Shows the marker's name (or MGRS if no name is set) and has buttons to pan to the marker on the map and to remove the marker from the route.
export default function RPMarker({marker, onRequestRemove}: RPMarkerProps) {
    const onPan = useCallback(() => {
        AppState.MapData.goTo({lat: marker.lat, lon: marker.lon});
    }, [marker]);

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
            <IconButton size="small" sx={BtnStyle} onClick={onPan} title="Pan to marker">
                <GpsFixed />
            </IconButton>
            <IconButton size="small" sx={BtnStyle} onClick={() => onRequestRemove(marker)} title="Remove marker from route">
                <Delete />
            </IconButton>
        </Box>
    )
}