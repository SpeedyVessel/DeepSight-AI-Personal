import { Box, IconButton, SxProps, Typography } from "@mui/material";
import { Delete, GpsFixed } from "@mui/icons-material";
import { MarkerData } from "../../types";
import { useCallback, useEffect, useRef, useState } from "react";

export interface RPMarkerProps {
    readonly marker: MarkerData;
    onRequestRemove: (marker: Readonly<MarkerData>) => void;
}

const ContainerStyle: SxProps = {display: 'flex', gap: '2px', alignItems: 'center', flexDirection: 'row', width: '100%'}
const TextStyle: SxProps = { flex: '1 0 0', textOverflow: 'ellipsis', cursor: 'pointer' }
const BtnStyle: SxProps = { flex: '0 1 auto' }

export default function RPMarker({marker, onRequestRemove}: RPMarkerProps) {
    const [editableName, setEditableName] = useState(false);
    const nameRef = useRef<HTMLSpanElement>(null);

    const onPan = useCallback(() => {
        AppState.MapData.goTo({lat: marker.lat, lon: marker.lon});
    }, [marker]);

    const onNameDoubleClick = useCallback((e: React.MouseEvent<HTMLSpanElement>) => {
        setEditableName(true);
    }, []);

    const onNameBlur = useCallback((e: React.FocusEvent<HTMLSpanElement>) => {
        setEditableName(false);
        if(marker.name === e.currentTarget.textContent) return; // no change
        AppState.MapData.setMarkerName(marker.id, e.currentTarget.textContent ?? "");
    }, [marker]);

    const onEnterPressed = useCallback((e: React.KeyboardEvent<HTMLSpanElement>) => {
        if(e.key === 'Enter') {
            e.currentTarget.blur();
        }
    }, []);

    useEffect(() => {
        if(editableName) {
            nameRef.current?.focus();
        }
    }, [editableName])

    return (
        <Box sx={ContainerStyle}>
            <Typography ref={nameRef} variant="subtitle1" sx={TextStyle} title="Double-click to edit" contentEditable={editableName} onDoubleClick={onNameDoubleClick} onBlur={onNameBlur} onKeyUp={onEnterPressed}>
                {marker.name || marker.mgrs}
            </Typography>
            <IconButton size="small" sx={BtnStyle} onClick={onPan} title="Pan to marker">
                <GpsFixed />
            </IconButton>
            <IconButton size="small" sx={BtnStyle} onClick={() => onRequestRemove(marker)} title="Remove marker from route">
                <Delete />
            </IconButton>
        </Box>
    )
}