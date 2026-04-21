import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Box, CircularProgress, IconButton, Paper, Tab, Tabs, TextField, Typography, keyframes } from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import SendIcon from "@mui/icons-material/Send";
import WbSunnyOutlinedIcon from "@mui/icons-material/WbSunnyOutlined";
import WbCloudyOutlinedIcon from "@mui/icons-material/WbCloudyOutlined";
import CloudOutlinedIcon from "@mui/icons-material/CloudOutlined";
import ThunderstormOutlinedIcon from "@mui/icons-material/ThunderstormOutlined";
import GrainOutlinedIcon from "@mui/icons-material/GrainOutlined";
import type { MarkerData } from "../../types";
import { ChatMessageSource } from "../../types";
import { useDataStoreValue } from "../../DataStore";
import type { SidebarResponse } from "../../../API/API";
import { EditableTypography } from "../../../MiscElements";
import { styled } from "@mui/material/styles";
import Markdown from "react-markdown";
import { MarkdownAllowedElements } from "../../ChatSidebar/ChatView";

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
    humidity?: number;
    rainChance?: number;
    updatedAt: string;
}

type IconKey = "storm" | "rain" | "cloudy" | "partly" | "sunny";

interface ForecastRow {
    iconKey: IconKey;
    temperature: number;
    unit: "C" | "F";
    dateLabel: string;
    rainChance?: number;
    wind: number;
    windUnit: "km/h" | "mph";
}

interface OpenMeteoCurrent {
    time?: string;
    temperature_2m?: number;
    apparent_temperature?: number;
    relative_humidity_2m?: number;
    wind_speed_10m?: number;
    wind_gusts_10m?: number;
    weather_code?: number;
    visibility?: number;
}

interface OpenMeteoHourly {
    time?: string[];
    precipitation_probability?: number[];
    visibility?: number[];
}

interface OpenMeteoDaily {
    time?: string[];
    weather_code?: number[];
    temperature_2m_max?: number[];
    precipitation_probability_max?: number[];
    wind_speed_10m_max?: number[];
}

interface OpenMeteoResponse {
    current?: OpenMeteoCurrent;
    hourly?: OpenMeteoHourly;
    daily?: OpenMeteoDaily;
}

const USER_MESSAGE_STYLE = {
    maxWidth: "75%",
    position: "relative",
    padding: 1,
    marginLeft: "auto",
    overflowWrap: "break-word",
    wordWrap: "break-word",
    hyphens: "auto",
} as const;

const SYSTEM_MESSAGE_STYLE = {
    width: "100%",
    position: "relative",
    overflowWrap: "break-word",
    wordWrap: "break-word",
    hyphens: "auto",
} as const;

const shimmer = keyframes`
  0% { background-position: -200% 0; }
  100% { background-position: 200% 0; }
`;

const ShimmerText = styled(Typography)({
    display: "inline-block",
    background: "linear-gradient(90deg, #b8c0cc 25%, #ffffff 50%, #b8c0cc 75%)",
    backgroundSize: "200% auto",
    color: "transparent",
    WebkitBackgroundClip: "text",
    backgroundClip: "text",
    animation: `${shimmer} 2s linear infinite`,
});

function resolveChatMessageStyle(source: ChatMessageSource, isError?: boolean) {
    const style = source === ChatMessageSource.System ? SYSTEM_MESSAGE_STYLE : USER_MESSAGE_STYLE;
    if (isError) {
        return { ...style, color: "#ff8383" };
    }

    return style;
}

function weatherCodeToCondition(code?: number): string {
    if (code == null) return "Observed Conditions";
    if (code === 0) return "Clear";
    if (code === 1 || code === 2) return "Partly Cloudy";
    if (code === 3) return "Overcast";
    if (code === 45 || code === 48) return "Fog";
    if (code >= 51 && code <= 67) return "Rain";
    if ((code >= 71 && code <= 77) || (code >= 85 && code <= 86)) return "Snow";
    if (code >= 80 && code <= 82) return "Rain Showers";
    if (code >= 95) return "Thunderstorm";
    return "Observed Conditions";
}

function weatherCodeToIconKey(code?: number): IconKey {
    if (code == null) return "cloudy";
    if (code >= 95) return "storm";
    if ((code >= 51 && code <= 67) || (code >= 80 && code <= 82)) return "rain";
    if (code === 0) return "sunny";
    if (code === 1 || code === 2) return "partly";
    return "cloudy";
}

function findHourIndex(hourly?: OpenMeteoHourly, currentTime?: string): number {
    if (!hourly?.time?.length || !currentTime) return -1;
    return hourly.time.indexOf(currentTime);
}

function metersToMiles(meters: number): number {
    return meters / 1609.344;
}

function getGridWeatherView(weatherData?: GridWeatherData): WeatherView | null {
    if (!weatherData) return null;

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
        humidity: undefined,
        rainChance: undefined,
        updatedAt: "Source: GetGridSections.weather.data",
    };
}

function getCoordinateWeatherView(data: OpenMeteoResponse): WeatherView | null {
    const current = data.current;
    if (!current) return null;

    const hourIndex = findHourIndex(data.hourly, current.time);
    const rainChance = hourIndex >= 0
        ? data.hourly?.precipitation_probability?.[hourIndex]
        : data.hourly?.precipitation_probability?.[0] ?? data.daily?.precipitation_probability_max?.[0];

    const visibilityRaw = current.visibility ?? (hourIndex >= 0 ? data.hourly?.visibility?.[hourIndex] : data.hourly?.visibility?.[0]);
    const visibilityMiles = visibilityRaw == null
        ? 0
        : visibilityRaw > 1000
            ? metersToMiles(visibilityRaw)
            : visibilityRaw;

    return {
        condition: weatherCodeToCondition(current.weather_code),
        temperature: Math.round(current.temperature_2m ?? 0),
        temperatureUnit: "F",
        feelsLike: Math.round(current.apparent_temperature ?? current.temperature_2m ?? 0),
        feelsLikeUnit: "F",
        wind: Math.round(current.wind_speed_10m ?? 0),
        windUnit: "mph",
        windGusts: Math.round(current.wind_gusts_10m ?? current.wind_speed_10m ?? 0),
        windGustsUnit: "mph",
        visibility: Math.round(visibilityMiles),
        visibilityUnit: "mi",
        humidity: current.relative_humidity_2m != null ? Math.round(current.relative_humidity_2m) : undefined,
        rainChance: rainChance != null ? Math.round(rainChance) : undefined,
        updatedAt: "Source: Open-Meteo by coordinates",
    };
}

function iconKeyForWeather(rainChance?: number): IconKey {
    if (rainChance == null) return "cloudy";
    if (rainChance >= 70) return "storm";
    if (rainChance >= 45) return "rain";
    if (rainChance >= 30) return "cloudy";
    if (rainChance >= 15) return "partly";
    return "sunny";
}

function getForecastRows(coordinateData?: OpenMeteoResponse | null): ForecastRow[] {
    const daily = coordinateData?.daily;
    if (!daily?.time?.length) return [];

    const rows: ForecastRow[] = [];
    const max = Math.min(5, daily.time.length);

    for (let i = 0; i < max; i += 1) {
        const rawDate = daily.time[i];
        const date = rawDate ? new Date(rawDate) : new Date();
        const dateLabel = `${date.getMonth() + 1}/${date.getDate()}/${date.getFullYear()}`;

        const dailyTemp = daily.temperature_2m_max?.[i];
        const dailyWind = daily.wind_speed_10m_max?.[i];
        if (dailyTemp == null || dailyWind == null) {
            continue;
        }

        rows.push({
            iconKey: weatherCodeToIconKey(daily.weather_code?.[i]),
            temperature: Math.round(dailyTemp),
            unit: "F",
            dateLabel,
            rainChance: daily.precipitation_probability_max?.[i] != null ? Math.round(daily.precipitation_probability_max[i]!) : undefined,
            wind: Math.round(dailyWind),
            windUnit: "mph",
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

function formatWeatherValue(value?: number, suffix = ""): string {
    if (value == null) return "--";
    return `${value}${suffix}`;
}

export default function MarkerPopup(props: MarkerPopupProps) {
    const { marker, pixel, anchored = false, tab, onTabChange, onClose, weatherData } = props;
    const [coordinateWeather, setCoordinateWeather] = useState<OpenMeteoResponse | null>(null);
    const [loadingCoordinateWeather, setLoadingCoordinateWeather] = useState(true);
    const [chatInput, setChatInput] = useState("");
    const chats = useDataStoreValue("Chat", (state) => state.chats);
    const chatMessagesRef = useRef<HTMLDivElement | null>(null);

    const markerChat = useMemo(() => chats.find((chat) => chat.linkedId === marker.id) ?? null, [chats, marker.id]);
    const chatLoading = !!markerChat?.loadingText;

    useEffect(() => {
        if (tab !== 1 || markerChat) return;
        AppState.Chat.newChat(marker, false, false);
    }, [tab, markerChat, marker]);

    useEffect(() => {
        if (tab !== 1) return;
        chatMessagesRef.current?.scrollTo({
            top: chatMessagesRef.current.scrollHeight,
            behavior: "smooth",
        });
    }, [tab, markerChat?.messages.length, chatLoading]);

    const sendChatMessage = useCallback(() => {
        const text = chatInput.trim();
        if (!markerChat || !text) return;

        AppState.Chat.newChatMessage(markerChat.id, text, ChatMessageSource.User);
        setChatInput("");
    }, [chatInput, markerChat]);

    const onChatInputKeyUp = useCallback((event: React.KeyboardEvent) => {
        if (event.key === "Enter") {
            sendChatMessage();
        }
    }, [sendChatMessage]);

    useEffect(() => {
        const controller = new AbortController();
        setLoadingCoordinateWeather(true);
        setCoordinateWeather(null);

        const query = new URLSearchParams({
            latitude: marker.lat.toString(),
            longitude: marker.lon.toString(),
            current: "temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,wind_gusts_10m,weather_code,visibility",
            hourly: "precipitation_probability,visibility",
            daily: "weather_code,temperature_2m_max,precipitation_probability_max,wind_speed_10m_max",
            forecast_days: "5",
            temperature_unit: "fahrenheit",
            wind_speed_unit: "mph",
            timezone: "auto",
        });

        const url = `https://api.open-meteo.com/v1/forecast?${query.toString()}`;

        void fetch(url, { signal: controller.signal })
            .then((response) => {
                if (!response.ok) {
                    throw new Error(`Open-Meteo request failed: ${response.status}`);
                }

                return response.json() as Promise<OpenMeteoResponse>;
            })
            .then((data) => {
                setCoordinateWeather(data);
            })
            .catch((error: unknown) => {
                if (controller.signal.aborted) return;
                console.error("Failed to fetch coordinate weather", error);
                setCoordinateWeather(null);
            })
            .finally(() => {
                if (!controller.signal.aborted) {
                    setLoadingCoordinateWeather(false);
                }
            });

        return () => {
            controller.abort();
        };
    }, [marker.lat, marker.lon]);

    const weather = useMemo(() => {
        const fromCoordinates = coordinateWeather ? getCoordinateWeatherView(coordinateWeather) : null;
        if (fromCoordinates) {
            return fromCoordinates;
        }

        return getGridWeatherView(weatherData);
    }, [coordinateWeather, weatherData]);

    const forecastRows = useMemo(() => getForecastRows(coordinateWeather), [coordinateWeather]);

    const heroIconKey = useMemo(() => {
        const weatherCode = coordinateWeather?.current?.weather_code;
        if (weatherCode != null) {
            return weatherCodeToIconKey(weatherCode);
        }

        return iconKeyForWeather(weather?.rainChance);
    }, [coordinateWeather, weather?.rainChance]);

    const onNameChange = useCallback((newName: string) => {
        if(!AppState.MapData.setMarkerName(marker.id, newName)) {
            console.error("Failed to set marker name to " + newName);
        }
    }, [marker.id]);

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
                        {loadingCoordinateWeather && !weather && (
                            <Box
                                sx={{
                                    display: "grid",
                                    placeItems: "center",
                                    minHeight: 220,
                                    p: 2,
                                    gap: 1,
                                    borderBottom: "1px solid rgba(255,255,255,0.14)",
                                }}
                            >
                                <CircularProgress size={26} sx={{ color: "#f3f3f3" }} />
                                <Typography variant="body2">Loading weather data...</Typography>
                            </Box>
                        )}

                        {!loadingCoordinateWeather && !weather && (
                            <Box
                                sx={{
                                    display: "grid",
                                    placeItems: "center",
                                    minHeight: 220,
                                    p: 2,
                                    borderBottom: "1px solid rgba(255,255,255,0.14)",
                                }}
                            >
                                <Typography variant="body2">Weather data unavailable.</Typography>
                            </Box>
                        )}

                        {weather && (
                            <>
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
                                        <Typography variant="body2">{formatWeatherValue(weather.rainChance, "%")} chance of rain</Typography>
                                        <Typography variant="body2">
                                            Wind: {weather.wind} {weather.windUnit} | Gusts: {weather.windGusts} {weather.windGustsUnit}
                                        </Typography>
                                        <Typography variant="body2">
                                            Visibility: {weather.visibility} {weather.visibilityUnit} | Humidity: {formatWeatherValue(weather.humidity, "%")}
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
                                            {formatWeatherValue(row.rainChance, "%")} rain | Wind: {row.wind} {row.windUnit}
                                        </Typography>
                                    </Box>
                                ))}

                                <Typography variant="caption" sx={{ display: "block", px: 1, py: 0.8, opacity: 0.75 }}>
                                    {weather.updatedAt}
                                </Typography>
                            </>
                        )}
                    </Box>
                )}

                {tab === 1 && (
                    <Paper sx={{ width: "100%", height: 320 }} elevation={0}>
                        <Box sx={{ display: "flex", flexDirection: "column", width: "100%", height: "100%", overflow: "hidden" }}>
                            <Box
                                ref={chatMessagesRef}
                                sx={{
                                    flexGrow: 1,
                                    width: "100%",
                                    display: "flex",
                                    flexDirection: "column",
                                    gap: 1,
                                    padding: 1,
                                    minHeight: 0,
                                    overflowY: "auto",
                                    border: "1px solid rgba(255,255,255,0.16)",
                                    bgcolor: "rgba(26,26,26,0.9)",
                                }}
                            >
                                {!markerChat && <ShimmerText variant="body2">Preparing marker chat...</ShimmerText>}
                                {markerChat?.messages.map((msg) => (
                                    <Paper
                                        key={msg.id}
                                        sx={resolveChatMessageStyle(msg.source, msg.isError)}
                                        elevation={msg.source === ChatMessageSource.System ? 2 : 10}
                                    >
                                        <Markdown   allowedElements={MarkdownAllowedElements} 
                                                    unwrapDisallowed={true} 
                                                    components={{a: () => null, img: () => null}}>
                                            {msg.data}
                                        </Markdown>
                                    </Paper>
                                ))}
                                {chatLoading && markerChat && <ShimmerText variant="caption">Loading...</ShimmerText>}
                            </Box>

                            <Box sx={{ display: "flex", width: "100%", flexDirection: "row", minHeight: 0, mt: 1 }}>
                                <TextField
                                    placeholder="Ask about this marker..."
                                    variant="outlined"
                                    size="small"
                                    sx={{ flexGrow: 1 }}
                                    onChange={(event) => setChatInput(event.target.value)}
                                    disabled={chatLoading || !markerChat}
                                    value={chatInput}
                                    onKeyUp={onChatInputKeyUp}
                                />
                                <IconButton onClick={sendChatMessage} disabled={!markerChat || chatLoading || !chatInput.trim()}>
                                    <SendIcon />
                                </IconButton>
                            </Box>
                        </Box>
                    </Paper>
                )}
            </Box>
        </Paper>
    );
}

