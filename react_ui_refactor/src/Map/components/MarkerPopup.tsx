import React from "react";
import { Box, IconButton, Paper, Tab, Tabs, Typography } from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import type { MarkerData } from "../../App/types";

export interface MarkerPopupProps {
    marker: MarkerData;
    pixel: { x: number; y: number };
    tab: number;
    onTabChange: (tab: number) => void;
    onClose: () => void;
}

export default function MarkerPopup(props: MarkerPopupProps) {
    const { marker, pixel, tab, onTabChange, onClose } = props;

    return (
        <Paper
            elevation={8}
            sx={{
                position: "absolute",
                left: pixel.x,
                top: pixel.y,
                transform: "translate(-50%, calc(-100% - 14px))",
                width: 340,
                maxWidth: "min(340px, calc(100vw - 24px))",
                borderRadius: 2,
                bgcolor: "rgba(30, 30, 30, 0.94)",
                color: "#fff",
                border: "1px solid rgba(255,255,255,0.12)",
                overflow: "hidden",
                pointerEvents: "auto",
            }}
        >
            <Box sx={{ px: 1, pt: 0.5, display: "flex", alignItems: "center" }}>
                <Tabs
                    value={tab}
                    onChange={(_, value: number) => onTabChange(value)}
                    textColor="inherit"
                    variant="fullWidth"
                    sx={{ minHeight: 36, "& .MuiTab-root": { minHeight: 36, fontSize: 12, color: "rgba(255,255,255,0.8)" } }}
                >
                    <Tab label="Overview" />
                    <Tab label="Details" />
                    <Tab label="Chat" />
                </Tabs>
                <IconButton size="small" onClick={onClose} sx={{ ml: 0.5, color: "rgba(255,255,255,0.85)" }}>
                    <CloseIcon fontSize="small" />
                </IconButton>
            </Box>
            <Box sx={{ px: 1.5, pb: 1.5, pt: 0.5 }}>
                {tab === 0 && (
                    <>
                        <Typography variant="subtitle2" sx={{ fontWeight: 700, mb: 0.75 }}>Marker</Typography>
                        <Typography variant="body2">ID: {marker.id}</Typography>
                        <Typography variant="body2">Lat: {marker.lat.toFixed(6)}</Typography>
                        <Typography variant="body2">Lon: {marker.lon.toFixed(6)}</Typography>
                    </>
                )}
                {tab === 1 && (
                    <>
                        <Typography variant="subtitle2" sx={{ fontWeight: 700, mb: 0.75 }}>Details</Typography>
                        <Typography variant="body2">MGRS: {marker.mgrs}</Typography>
                        <Typography variant="body2">Created: {new Date(marker.timestamp).toLocaleString()}</Typography>
                        <Typography variant="caption" sx={{ opacity: 0.75, display: "block", mt: 1 }}>
                            Right-click marker on map to remove it.
                        </Typography>
                    </>
                )}
                {tab === 2 && <Typography variant="body2">Chat integration placeholder for this marker.</Typography>}
            </Box>
        </Paper>
    );
}
