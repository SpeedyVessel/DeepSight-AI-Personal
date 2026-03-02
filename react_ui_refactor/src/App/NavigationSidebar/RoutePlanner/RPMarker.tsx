import { Box, IconButton, SxProps, Typography } from "@mui/material";
import { MarkerFeature } from "../../../Map";
import { Delete, GpsFixed } from "@mui/icons-material";

export interface RPMarkerProps {
    readonly marker: MarkerFeature;
    onRequestRemove: (marker: Readonly<MarkerFeature>) => void;
}

const ContainerStyle: SxProps = {display: 'flex', gap: '2px', alignItems: 'center', flexDirection: 'row', width: '100%'}
const TextStyle: SxProps = { flex: '1 0 0', textOverflow: 'ellipsis' }
const BtnStyle: SxProps = { flex: '0 1 auto' }

export default function RPMarker({marker, onRequestRemove}: RPMarkerProps) {
    return (
        <Box sx={ContainerStyle}>
            <Typography variant="subtitle1" sx={TextStyle}>{marker.name}</Typography>
            <IconButton size="small" sx={BtnStyle}>
                <GpsFixed />
            </IconButton>
            <IconButton size="small" sx={BtnStyle} onClick={() => onRequestRemove(marker)}>
                <Delete />
            </IconButton>
        </Box>
    )
}