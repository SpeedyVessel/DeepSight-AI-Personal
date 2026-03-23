import React from "react";
import { Box, IconButton, Paper, Tab, Tabs, Typography } from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import type { MarkerData } from "../../App/types";
import type { SidebarResponse } from "../../API/API";

type GridWeatherData = NonNullable<NonNullable<SidebarResponse["weather"]>["data"]>;

type GenericSection = Record<string, unknown>;

export interface MarkerPopupProps {
    marker: MarkerData;
    pixel: { x: number; y: number };
    tab: number;
    onTabChange: (tab: number) => void;
    onClose: () => void;
    weatherData?: GridWeatherData;
    gridSections?: SidebarResponse;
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

function getSectionObject(gridSections: SidebarResponse | undefined, key: string): GenericSection | null {
    if (!gridSections) {
        return null;
    }

    const candidate = (gridSections as Record<string, unknown>)[key];
    if (!candidate || typeof candidate !== "object" || Array.isArray(candidate)) {
        return null;
    }

    return candidate as GenericSection;
}

function renderSectionObject(section: GenericSection) {
    const entries = Object.entries(section);
    if (!entries.length) {
        return <Typography variant="body2">No fields in this section.</Typography>;
    }

    return entries.map(([key, value]) => (
        <Typography key={key} variant="body2">
            {key}: {typeof value === "object" ? JSON.stringify(value) : String(value)}
        </Typography>
    ));
}

export default function MarkerPopup(props: MarkerPopupProps) {
    const { marker, pixel, tab, onTabChange, onClose, weatherData, gridSections } = props;
    const mockWeather = getMarkerMockWeather(marker);
    const riskSection = getSectionObject(gridSections, "risk");
    const piracySection = getSectionObject(gridSections, "piracy");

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
                    variant="scrollable"
                    allowScrollButtonsMobile
                    sx={{ minHeight: 36, "& .MuiTab-root": { minHeight: 36, fontSize: 12, color: "rgba(255,255,255,0.8)" } }}
                >
                    <Tab label="Overview" />
                    <Tab label="Details" />
                    <Tab label="Weather" />
                    <Tab label="Risk" />
                    <Tab label="Piracy" />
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
                {tab === 2 && (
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
                {tab === 3 && (
                    <>
                        <Typography variant="subtitle2" sx={{ fontWeight: 700, mb: 0.75 }}>Risk</Typography>
                        {riskSection ? renderSectionObject(riskSection) : <Typography variant="body2">No risk data yet.</Typography>}
                    </>
                )}
                {tab === 4 && (
                    <>
                        <Typography variant="subtitle2" sx={{ fontWeight: 700, mb: 0.75 }}>Piracy</Typography>
                        {piracySection ? renderSectionObject(piracySection) : <Typography variant="body2">No piracy data yet.</Typography>}
                    </>
                )}
                {tab === 5 && <Typography variant="body2">Chat integration placeholder for this marker.</Typography>}
            </Box>
        </Paper>
    );
}
