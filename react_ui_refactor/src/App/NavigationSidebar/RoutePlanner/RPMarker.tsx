import { Box, IconButton, SxProps, Typography } from "@mui/material";
import { Delete, GpsFixed } from "@mui/icons-material";
import { MarkerData } from "../../types";
import { useCallback } from "react";

export interface RPMarkerProps {
    readonly marker: MarkerData;
    onRequestRemove: (marker: Readonly<MarkerData>) => void;
}

const ContainerStyle: SxProps = {display: 'flex', gap: '2px', alignItems: 'center', flexDirection: 'row', width: '100%'}
const TextStyle: SxProps = { flex: '1 0 0', textOverflow: 'ellipsis' }
const BtnStyle: SxProps = { flex: '0 1 auto' }

export default function RPMarker({marker, onRequestRemove}: RPMarkerProps) {
    const onPan = useCallback(() => {
        AppState.MapData.goTo({lat: marker.lat, lon: marker.lon});
    }, [marker]);
    return (
        <Box sx={ContainerStyle}>
            <Typography variant="subtitle1" sx={TextStyle}>{marker.name || marker.mgrs}</Typography>
            <IconButton size="small" sx={BtnStyle} onClick={onPan}>
                <GpsFixed />
            </IconButton>
            <IconButton size="small" sx={BtnStyle} onClick={() => onRequestRemove(marker)}>
                <Delete />
            </IconButton>
        </Box>
    )
}