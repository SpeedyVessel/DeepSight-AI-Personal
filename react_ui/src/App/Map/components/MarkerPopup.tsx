import { useCallback, useEffect, useMemo, useState } from "react";
import { Box, CircularProgress, IconButton, Paper, Tab, Tabs, Typography } from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import WbSunnyOutlinedIcon from "@mui/icons-material/WbSunnyOutlined";
import WbCloudyOutlinedIcon from "@mui/icons-material/WbCloudyOutlined";
import CloudOutlinedIcon from "@mui/icons-material/CloudOutlined";
import ThunderstormOutlinedIcon from "@mui/icons-material/ThunderstormOutlined";
import GrainOutlinedIcon from "@mui/icons-material/GrainOutlined";
import type { MarkerData } from "../../types";
import { useDataStoreValue } from "../../DataStore";
import type { GridSections } from "../../../API/API";
import { EditableTypography } from "../../../MiscElements";
import ChatView from "../../ChatSidebar/ChatView";
import ChatTitle from "../../ChatSidebar/ChatTitle";
import ChatList from "../../ChatSidebar/ChatList";

// MarkerPopup renders marker-scoped weather + chat UX inside an OL overlay host.
// Weather prefers backend grid-section data, then falls back to coordinate-based
// Open-Meteo data so the popup stays useful when section data is missing.
type GridWeatherData = NonNullable<NonNullable<GridSections["weather"]>["data"]>;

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

function formatIncidentDate(value?: string): string {
    if (!value) {
        return "N/A";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return value;
    }

    return date.toLocaleDateString("en-US", {
        year: "numeric",
        month: "long",
        day: "numeric",
    });
}

export default function MarkerPopup(props: MarkerPopupProps) {
    const { marker, pixel, anchored = false, tab, onTabChange, onClose, weatherData } = props;
    const [coordinateWeather, setCoordinateWeather] = useState<OpenMeteoResponse | null>(null);
    const [loadingCoordinateWeather, setLoadingCoordinateWeather] = useState(true);
    const allChats = useDataStoreValue('Chat', s => s.chats);
    const chats = useMemo(() => 
        allChats.filter(c => !c.isForRoute && c.linkedId === props.marker.id)
        .sort((a, b) => b.lastDate - a.lastDate), 
    [allChats, props.marker.id])
    const allIncidents = useDataStoreValue(
        "MapData",
        state => state.incidents
    );
    const markerIncidents = useMemo(() => {
        let incidents;

        if (marker.piracyIncidents?.length) {
            incidents = marker.piracyIncidents;
        } else if (marker.piracyIncident) {
            incidents = [marker.piracyIncident];
        } else {
            incidents = allIncidents.filter(
                incident => incident.parentMarkerId === marker.id
            );
        }

        return [...incidents].sort((a, b) => {
            const dateA = a.incident_date
                ? new Date(a.incident_date).getTime()
                : -Infinity;

            const dateB = b.incident_date
                ? new Date(b.incident_date).getTime()
                : -Infinity;

            return dateB - dateA;
        });
    }, [allIncidents, marker]);
    const [focusedChatID, setFocusedChatID] = useState<string | null>(null);
    const focusedChat = (focusedChatID ? chats.find(c => c.id === focusedChatID) : null) || null;
    const [dragOffset, setDragOffset] = useState({ x: 0, y: 0 });
    const [isDragging, setIsDragging] = useState(false);
    const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
    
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

    const onNewChatRequested = useCallback((markerId: string) => {
        if(markerId !== props.marker.id) return;
        let chatId = "";
        const destructor = AppState.Chat.onEvent('newChat', e => chatId = e.chat.id);
        AppState.Chat.newChat(props.marker, false);
        destructor();
        if(!chatId) return;
        setFocusedChatID(chatId);
    }, [props.marker, props.marker.id]);

    const handleDragStart = (e: React.MouseEvent) => {
        e.preventDefault();
        setIsDragging(true);

        setDragStart({
            x: e.clientX - dragOffset.x,
            y: e.clientY - dragOffset.y,
        });
    };

    const handleDragMove = useCallback((e: MouseEvent) => {
        if (!isDragging) return;

        setDragOffset({
            x: e.clientX - dragStart.x,
            y: e.clientY - dragStart.y,
        });
    }, [isDragging, dragStart]);

    const handleDragEnd = useCallback(() => {
        setIsDragging(false);
    }, []);

    useEffect(() => {
        if (!isDragging) return;

        window.addEventListener("mousemove", handleDragMove);
        window.addEventListener("mouseup", handleDragEnd);
        window.addEventListener("mouseleave", handleDragEnd);

        return () => {
            window.removeEventListener("mousemove", handleDragMove);
            window.removeEventListener("mouseup", handleDragEnd);
            window.removeEventListener("mouseleave", handleDragEnd);
        };
    }, [isDragging, handleDragMove, handleDragEnd]);

    // When a chat is removed, if the chat was focused, unfocus it.
    useEffect(() => AppState.Chat.onEvent('chatRemoved', e => {
        setFocusedChatID(v => v === e.chat.id ? null : v);
    }), [])

    // AI-fix: Clear focused chat ID when marker ID changes.
    useEffect(() => setFocusedChatID(null), [props.marker.id]);

    return (
        <Paper
            elevation={10}
            sx={{
                userSelect: isDragging ? "none" : "auto",
                position: "absolute",
                left: 40,
                top: 100,
                transform: `translate(${dragOffset.x}px, ${dragOffset.y}px)`,
                width: 440,
                maxWidth: "min(440px, calc(100vw - 24px))",
                maxHeight: "70vh",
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
                onMouseDown={handleDragStart}
                sx={{
                    px: 1.5,
                    py: 1,
                    display: "grid",
                    gridTemplateColumns: "1fr max-content",
                    alignItems: "center",
                    borderBottom: "1px solid rgba(255,255,255,0.16)",
                    bgcolor: "rgba(30,30,30,0.96)",
                    cursor: isDragging ? "grabbing" : "grab",
                    userSelect: "none",
                }}
            >
                <EditableTypography variant="h6" sx={{ fontSize: 30, fontWeight: 500 }} onTextChange={onNameChange}>
                    {marker.name || `Point ${marker.mgrs}`}
                </EditableTypography>
                <IconButton size="small" onMouseDown={(e) => e.stopPropagation()} onClick={onClose} sx={{ color: "#f5f5f5", border: "1px solid rgba(255,255,255,0.2)", borderRadius: 1 }}>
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
                <Tab label="Piracy" />
                <Tab label="Chat" />
            </Tabs>

            <Box sx={{ px: 1.5, pb: 1.5, pt: 1, maxHeight: "calc(70vh - 110px)", overflowY: "auto" }}>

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
                    <Box
                        sx={{
                            border: "1px solid rgba(255,255,255,0.16)",
                            bgcolor: "rgba(26,26,26,0.9)",
                        }}
                    >
                        {markerIncidents.length === 0 ? (
                            <Typography sx={{ p: 2 }}>
                                No piracy incidents found for this marker.
                            </Typography>
                        ) : (
                            <>
                                <Typography
                                    sx={{
                                        px: 2,
                                        py: 1.5,
                                        fontWeight: 600,
                                        borderBottom: "1px solid rgba(255,255,255,0.12)",
                                    }}
                                >
                                    {markerIncidents.length} Piracy Incident
                                    {markerIncidents.length !== 1 ? "s" : ""}
                                </Typography>

                                {/*Loops through each incident and creates one display section for it*/}
                                {markerIncidents.map((incident, index) => (
                                    <Box
                                        key={incident.id ?? incident.incident_id ?? index}
                                        sx={{
                                            px: 2,
                                            py: 1.5,
                                            borderBottom: "1px solid rgba(255,255,255,0.12)",
                                        }}
                                    >
                                        <Typography sx={{ fontWeight: 600 }}>
                                            Incident {index + 1}
                                        </Typography>

                                        <Typography variant="body2">
                                            <strong>ID:</strong>{" "}
                                            {incident.id ?? incident.incident_id ?? "N/A"}
                                        </Typography>

                                        <Typography variant="body2">
                                            <strong>Incident Date:</strong>{" "}
                                            {formatIncidentDate(incident.incident_date)}
                                        </Typography>

                                        <Typography variant="body2">
                                            <strong>Attack Type:</strong>{" "}
                                            {incident.attack_type ?? "N/A"}
                                        </Typography>

                                        <Typography variant="body2">
                                            <strong>Vessel Type:</strong>{" "}
                                            {incident.vessel_type ?? "N/A"}
                                        </Typography>

                                        <Typography variant="body2">
                                            <strong>Vessel Name:</strong>{" "}
                                            {incident.vessel_name ?? "N/A"}
                                        </Typography>

                                        <Typography variant="body2">
                                            <strong>Threat Level:</strong>{" "}
                                            {incident.threat_level ?? "N/A"}
                                        </Typography>

                                        <Typography variant="body2">
                                            <strong>Violence Level:</strong>{" "}
                                            {incident.violence_level ?? "N/A"}
                                        </Typography>

                                        <Typography variant="body2">
                                            <strong>Deaths:</strong>{" "}
                                            {incident.deaths ?? 0}
                                        </Typography>

                                        <Typography variant="body2">
                                            <strong>Injuries:</strong>{" "}
                                            {incident.injuries ?? 0}
                                        </Typography>

                                        <Typography
                                            variant="body2"
                                            sx={{ mt: 1 }}
                                        >
                                            <strong>Description:</strong>{" "}
                                            {incident.description ?? "N/A"}
                                        </Typography>
                                    </Box>
                                ))}
                            </>
                        )}
                    </Box>
                )}

                {tab === 2 && (
                    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1, height: 396, minHeight: 0} /*Eyeballed height seems to work*/}>
                        <ChatTitle focusedChat={focusedChat} onUnfocusChatRequested={() => setFocusedChatID(null)} explicitMarkerId={props.marker.id} onNewChatRequested={onNewChatRequested}/>
                        <Box sx={{flex: '1 1 0', minHeight: 0, overflow: "hidden"} /*AI-Fix: overflow issues*/}>
                            {!chats.length ? 
                                <Typography sx={{margin: 1}}>No chats currently, start a chat by clicking the New Chat button!</Typography> : 
                                    focusedChat ? <ChatView chat={focusedChat}/> : <ChatList chats={chats} onFocusChatRequested={id => setFocusedChatID(id)}/>}
                        </Box>
                    </Box>
                )}
            </Box>
        </Paper>
    );
}