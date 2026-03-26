import React from "react";
import { Box, IconButton, Paper, Tab, Tabs, Typography } from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import type { MarkerData } from "../../App/types";
import type { SidebarResponse } from "../../API/API";

type GridWeatherData = NonNullable<NonNullable<SidebarResponse["weather"]>["data"]>;

export interface MarkerPopupProps {
    marker: MarkerData;
    pixel: { x: number; y: number };
    tab: number;
    onTabChange: (tab: number) => void;
    onClose: () => void;
    weatherData?: GridWeatherData;
}

interface MockWeather {
    condition: string;
    temperatureF: number;
    feelsLikeF: number;
    humidityPct: number;
    windMph: number;
    visibilityMi: number;
    updatedAt: string;
}

const WEATHER_META: Partial<Record<keyof GridWeatherData, { label: string; unit?: string }>> = {
    temperature_2m: { label: "Temp", unit: "C" },
    apparent_temperature: { label: "Feels like", unit: "C" },
    visibility: { label: "Visibility", unit: "km" },
    wind_speed_10m: { label: "Wind", unit: "km/h" },
    wind_gusts_10m: { label: "Wind gusts", unit: "km/h" },
};

function getMarkerMockWeather(marker: MarkerData): MockWeather {
    const seed = marker.id
        .split("")
        .reduce((acc, ch) => acc + ch.charCodeAt(0), 0);

    const conditions = ["Clear", "Partly Cloudy", "Overcast", "Light Rain"] as const;
    const condition = conditions[seed % conditions.length];

    const temperatureF = 62 + (seed % 24);
    const feelsLikeF = temperatureF + ((seed % 5) - 2);
    const humidityPct = 38 + (seed % 45);
    const windMph = 4 + (seed % 14);
    const visibilityMi = 6 + (seed % 5);

    return {
        condition,
        temperatureF,
        feelsLikeF,
        humidityPct,
        windMph,
        visibilityMi,
        updatedAt: "2026-03-22 13:30 ET",
    };
}

export default function MarkerPopup(props: MarkerPopupProps) {
    const { marker, pixel, tab, onTabChange, onClose, weatherData } = props;
    const mockWeather = getMarkerMockWeather(marker);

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
                    <Tab label="Details" />
                    <Tab label="Weather" />
                    <Tab label="Chat" />
                </Tabs>
                <IconButton size="small" onClick={onClose} sx={{ ml: 0.5, color: "rgba(255,255,255,0.85)" }}>
                    <CloseIcon fontSize="small" />
                </IconButton>
            </Box>
            <Box sx={{ px: 1.5, pb: 1.5, pt: 0.5 }}>
                {tab === 0 && (
                    <>
                        <Typography variant="subtitle2" sx={{ fontWeight: 700, mb: 0.75 }}>Details</Typography>
                        <Typography variant="body2">MGRS: {marker.mgrs}</Typography>
                        <Typography variant="body2">Created: {new Date(marker.timestamp).toLocaleString()}</Typography>
                        <Typography variant="caption" sx={{ opacity: 0.75, display: "block", mt: 1 }}>
                            Right-click marker on map to remove it.
                        </Typography>
                    </>
                )}
                {tab === 1 && (
                    <>
                        <Typography variant="subtitle2" sx={{ fontWeight: 700, mb: 0.75 }}>Weather</Typography>
                        {weatherData ? (
                            <>
                                {Object.entries(weatherData).map(([rawKey, value]) => {
                                    const key = rawKey as keyof GridWeatherData;
                                    const meta = WEATHER_META[key];
                                    const label = meta?.label ?? rawKey;
                                    const unit = meta?.unit ? ` ${meta.unit}` : "";
                                    return (
                                        <Typography key={rawKey} variant="body2">
                                            {label}: {value}{unit}
                                        </Typography>
                                    );
                                })}
                                <Typography variant="caption" sx={{ opacity: 0.75, display: "block", mt: 1 }}>
                                    Source: GetGridSections.weather.data
                                </Typography>
                            </>
                        ) : (
                            <>
                                <Typography variant="body2">Condition: {mockWeather.condition}</Typography>
                                <Typography variant="body2">Temp: {mockWeather.temperatureF} F</Typography>
                                <Typography variant="body2">Feels like: {mockWeather.feelsLikeF} F</Typography>
                                <Typography variant="body2">Humidity: {mockWeather.humidityPct}%</Typography>
                                <Typography variant="body2">Wind: {mockWeather.windMph} mph</Typography>
                                <Typography variant="body2">Visibility: {mockWeather.visibilityMi} mi</Typography>
                                <Typography variant="caption" sx={{ opacity: 0.75, display: "block", mt: 1 }}>
                                    Mock data (updated {mockWeather.updatedAt})
                                </Typography>
                            </>
                        )}
                    </>
                )}
                {tab === 2 && <Typography variant="body2">Chat integration placeholder for this marker.</Typography>}
            </Box>
        </Paper>
    );
}



