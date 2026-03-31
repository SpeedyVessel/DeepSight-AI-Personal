import React, { useCallback } from "react";
import { Box, IconButton, Paper, Tab, Tabs, Typography } from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import WbSunnyOutlinedIcon from "@mui/icons-material/WbSunnyOutlined";
import WbCloudyOutlinedIcon from "@mui/icons-material/WbCloudyOutlined";
import CloudOutlinedIcon from "@mui/icons-material/CloudOutlined";
import ThunderstormOutlinedIcon from "@mui/icons-material/ThunderstormOutlined";
import GrainOutlinedIcon from "@mui/icons-material/GrainOutlined";
import type { MarkerData } from "../../App/types";
import type { SidebarResponse } from "../../API/API";
import { EditableTypography } from "../../MiscElements";

type GridWeatherData = NonNullable<NonNullable<SidebarResponse["weather"]>["data"]>;

export interface MarkerPopupProps {
    marker: MarkerData;
    pixel?: { x: number; y: number };
    anchored?: boolean;
    tab: number;
    onTabChange: (tab: number) => void;
    onClose: () => void;
    weatherData?: GridWeatherData;
}

interface WeatherView {
    condition: string;
    temperature: number;
    temperatureUnit: "C" | "F";
    feelsLike: number;
    feelsLikeUnit: "C" | "F";
    wind: number;
    windUnit: "km/h" | "mph";
    windGusts: number;
    windGustsUnit: "km/h" | "mph";
    visibility: number;
    visibilityUnit: "km" | "mi";
    humidity: number;
    rainChance: number;
    updatedAt: string;
}

type IconKey = "storm" | "rain" | "cloudy" | "partly" | "sunny";

interface ForecastRow {
    iconKey: IconKey;
    temperature: number;
    unit: "C" | "F";
    dateLabel: string;
    rainChance: number;
    wind: number;
    windUnit: "km/h" | "mph";
}

function getSeed(input: string): number {
    return input.split("").reduce((acc, ch) => acc + ch.charCodeAt(0), 0);
}

function getMockWeather(marker: MarkerData): WeatherView {
    const seed = getSeed(marker.id);
    const conditions = ["Clear", "Partly Cloudy", "Overcast", "Light Rain"] as const;

    const temperature = 62 + (seed % 24);
    const feelsLike = temperature + ((seed % 5) - 2);
    const wind = 4 + (seed % 14);
    const windGusts = wind + 6 + (seed % 8);
    const visibility = 5 + (seed % 6);
    const humidity = 38 + (seed % 45);
    const rainChance = 10 + (seed % 65);

    return {
        condition: conditions[seed % conditions.length],
        temperature,
        temperatureUnit: "F",
        feelsLike,
        feelsLikeUnit: "F",
        wind,
        windUnit: "mph",
        windGusts,
        windGustsUnit: "mph",
        visibility,
        visibilityUnit: "mi",
        humidity,
        rainChance,
        updatedAt: "Mock weather snapshot",
    };
}

function getWeatherView(marker: MarkerData, weatherData?: GridWeatherData): WeatherView {
    if (!weatherData) {
        return getMockWeather(marker);
    }

    const seed = getSeed(marker.id);
    return {
        condition: weatherData.visibility < 3 ? "Low Visibility" : "Observed Conditions",
        temperature: Math.round(weatherData.temperature_2m),
        temperatureUnit: "C",
        feelsLike: Math.round(weatherData.apparent_temperature),
        feelsLikeUnit: "C",
        wind: Math.round(weatherData.wind_speed_10m),
        windUnit: "km/h",
        windGusts: Math.round(weatherData.wind_gusts_10m),
        windGustsUnit: "km/h",
        visibility: Math.round(weatherData.visibility),
        visibilityUnit: "km",
        humidity: 40 + (seed % 35),
        rainChance: 15 + (seed % 70),
        updatedAt: "Source: GetGridSections.weather.data",
    };
}

function iconKeyForWeather(rainChance: number): IconKey {
    if (rainChance >= 70) return "storm";
    if (rainChance >= 45) return "rain";
    if (rainChance >= 30) return "cloudy";
    if (rainChance >= 15) return "partly";
    return "sunny";
}

function getForecastRows(current: WeatherView): ForecastRow[] {
    const rows: ForecastRow[] = [];
    const now = new Date();

    for (let i = 0; i < 5; i += 1) {
        const date = new Date(now);
        date.setDate(now.getDate() + i + 1);
        const rainChance = Math.max(0, Math.min(100, current.rainChance + (i * 7 - 10)));

        rows.push({
            iconKey: iconKeyForWeather(rainChance),
            temperature: current.temperature + ((i % 3) - 1),
            unit: current.temperatureUnit,
            dateLabel: `${date.getMonth() + 1}/${date.getDate()}/${date.getFullYear()}`,
            rainChance,
            wind: Math.max(0, current.wind + (i - 1)),
            windUnit: current.windUnit,
        });
    }

    return rows;
}

function renderWeatherIcon(iconKey: IconKey, size: "large" | "small") {
    const sx = size === "large" ? { fontSize: 58, color: "#f3f3f3" } : { fontSize: 24, color: "#e5e7eb" };

    if (iconKey === "storm") return <ThunderstormOutlinedIcon sx={sx} />;
    if (iconKey === "rain") return <GrainOutlinedIcon sx={sx} />;
    if (iconKey === "cloudy") return <CloudOutlinedIcon sx={sx} />;
    if (iconKey === "partly") return <WbCloudyOutlinedIcon sx={sx} />;
    return <WbSunnyOutlinedIcon sx={sx} />;
}

export default function MarkerPopup(props: MarkerPopupProps) {
    const { marker, pixel, anchored = false, tab, onTabChange, onClose, weatherData } = props;
    const weather = getWeatherView(marker, weatherData);
    const forecastRows = getForecastRows(weather);
    const heroIconKey = iconKeyForWeather(weather.rainChance);

    const onNameChange = useCallback((newName: string) => {
        if(!AppState.MapData.setMarkerName(marker.id, newName)) {
            console.error("Failed to set marker name to " + newName);
        }
    }, []);

    return (
        <Paper
            elevation={10}
            sx={{
                position: anchored ? "relative" : "absolute",
                left: anchored ? undefined : pixel?.x,
                top: anchored ? undefined : pixel?.y,
                transform: anchored ? "none" : "translate(-50%, calc(-100% - 14px))",
                width: 500,
                maxWidth: "min(500px, calc(100vw - 24px))",
                borderRadius: 2,
                bgcolor: "rgba(18,18,18,0.94)",
                color: "#f5f5f5",
                border: "1px solid rgba(255,255,255,0.18)",
                overflow: "hidden",
                pointerEvents: "auto",
                boxShadow: "0 10px 24px rgba(0,0,0,0.5)",
            }}
        >
            <Box
                sx={{
                    px: 1.5,
                    py: 1,
                    display: "grid",
                    gridTemplateColumns: "1fr max-content",
                    alignItems: "center",
                    borderBottom: "1px solid rgba(255,255,255,0.16)",
                    bgcolor: "rgba(30,30,30,0.96)",
                }}
            >
                <EditableTypography variant="h6" sx={{ fontSize: 30, fontWeight: 500 }} onTextChange={onNameChange}>
                    {marker.name || `Point ${marker.mgrs}`}
                </EditableTypography>
                <IconButton size="small" onClick={onClose} sx={{ color: "#f5f5f5", border: "1px solid rgba(255,255,255,0.2)", borderRadius: 1 }}>
                    <CloseIcon fontSize="small" />
                </IconButton>
            </Box>

            <Tabs
                value={tab}
                onChange={(_, value: number) => onTabChange(value)}
                variant="fullWidth"
                sx={{
                    minHeight: 36,
                    borderBottom: "1px solid rgba(255,255,255,0.16)",
                    "& .MuiTab-root": {
                        minHeight: 36,
                        color: "rgba(245,245,245,0.82)",
                        textTransform: "none",
                        fontSize: 14,
                        borderRight: "1px solid rgba(255,255,255,0.16)",
                    },
                    "& .MuiTab-root:last-of-type": { borderRight: "none" },
                    "& .Mui-selected": { color: "#fff", fontWeight: 600 },
                }}
            >
                <Tab label="Weather" />
                <Tab label="Chat" />
            </Tabs>

            <Box sx={{ px: 1.5, pb: 1.5, pt: 1 }}>

                {tab === 0 && (
                    <Box sx={{ border: "1px solid rgba(255,255,255,0.16)", bgcolor: "rgba(26,26,26,0.9)" }}>
                        <Box
                            sx={{
                                display: "grid",
                                gridTemplateColumns: "96px 1fr",
                                gap: 1,
                                alignItems: "center",
                                p: 1,
                                borderBottom: "1px solid rgba(255,255,255,0.14)",
                            }}
                        >
                            <Box sx={{ textAlign: "center" }}>{renderWeatherIcon(heroIconKey, "large")}</Box>
                            <Box>
                                <Typography sx={{ fontSize: 58, lineHeight: 1, fontWeight: 500 }}>
                                    {weather.temperature}{"\u00B0"}
                                </Typography>
                                <Typography variant="body2">{weather.condition}</Typography>
                                <Typography variant="body2">{weather.rainChance}% chance of rain</Typography>
                                <Typography variant="body2">
                                    Wind: {weather.wind} {weather.windUnit} | Gusts: {weather.windGusts} {weather.windGustsUnit}
                                </Typography>
                                <Typography variant="body2">
                                    Visibility: {weather.visibility} {weather.visibilityUnit} | Humidity: {weather.humidity}%
                                </Typography>
                            </Box>
                        </Box>

                        {forecastRows.map((row) => (
                            <Box
                                key={row.dateLabel}
                                sx={{
                                    display: "grid",
                                    gridTemplateColumns: "44px 70px 1fr 1fr",
                                    alignItems: "center",
                                    px: 1,
                                    py: 0.7,
                                    borderBottom: "1px solid rgba(255,255,255,0.12)",
                                    fontSize: 14,
                                }}
                            >
                                <Box sx={{ textAlign: "center" }}>{renderWeatherIcon(row.iconKey, "small")}</Box>
                                <Typography variant="body2">{row.temperature}{"\u00B0"} {row.unit}</Typography>
                                <Typography variant="body2">{row.dateLabel}</Typography>
                                <Typography variant="body2">
                                    {row.rainChance}% rain | Wind: {row.wind} {row.windUnit}
                                </Typography>
                            </Box>
                        ))}

                        <Typography variant="caption" sx={{ display: "block", px: 1, py: 0.8, opacity: 0.75 }}>
                            {weather.updatedAt}
                        </Typography>
                    </Box>
                )}

                {tab === 1 && <Typography variant="body2">Chat integration placeholder for this marker.</Typography>}
            </Box>
        </Paper>
    );
}







