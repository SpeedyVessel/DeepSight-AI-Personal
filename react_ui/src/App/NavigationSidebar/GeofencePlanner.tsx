import { Box, Button, IconButton, Typography } from "@mui/material";
import DeleteIcon from "@mui/icons-material/Delete";
import LightbulbIcon from "@mui/icons-material/Lightbulb";
import GpsFixedIcon from "@mui/icons-material/GpsFixed";
import { useDataStoreValue } from "../DataStore";
import { useEffect, useState } from "react";
import RadioButtonCheckedIcon from "@mui/icons-material/RadioButtonChecked";
import RadioButtonUncheckedIcon from "@mui/icons-material/RadioButtonUnchecked";

export function GeofencePlanner() {
    const zones = useDataStoreValue("MapData", s => s.zones);
    const [drawingActive, setDrawingActive] = useState(false);

    useEffect(() => {
        const finished = () => setDrawingActive(false);

        window.addEventListener("geofenceDrawingFinished", finished);

        return () => {
            window.removeEventListener("geofenceDrawingFinished", finished);
        };
    }, []);
    return (
        <Box>
            <Button 
                variant={drawingActive ? "outlined" : "contained"}
                onClick={() => {
                    if (drawingActive){
                        window.dispatchEvent(new CustomEvent("cancelGeofenceDrawing"));
                        setDrawingActive(false);
                    } else{
                        window.dispatchEvent(new CustomEvent("startGeofenceDrawing"));
                        setDrawingActive(true);
                    }
                }}
            >
                {drawingActive ? "CANCEL GEOFENCE" : "NEW GEOFENCE"}
            </Button>
            
            {drawingActive && (
                <Typography sx={{ mt: 1 }}>
                    Click points on the map to draw the boundary.
                </Typography>
            )}

            {zones.size === 0 ? (
                <Typography sx={{ mt: 2 }}>
                    No geofences created yet.
                </Typography>
            ) : (
                Array.from(zones.values()).map((zone) => (
                    <Box
                        key={zone.id}
                        sx={{
                            mt: 2,
                            p: 2,
                            borderRadius: 1,
                            backgroundColor: "rgba(255,255,255,0.05)",
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "space-between",
                        }}
                    >
                        <Typography>
                            {zone.name}
                        </Typography>

                        <Box>
                            <IconButton
                                title="Delete geofence"
                                onClick={() => AppState.MapData.removeZone(zone.id)}
                            >
                                <DeleteIcon />
                            </IconButton>

                            <IconButton
                                title="Evaluate geofence"
                                onClick={async () => {
                                    const incidents = 
                                        await globalThis.Endpoint.getPiracyIncidentsInGeofence(
                                            zone.coordinates
                                        );

                                    console.log("Geofence incidents:", incidents);

                                    const incidentCount = incidents.length;

                                    let riskScore = 0;

                                    if (incidentCount === 0){
                                        riskScore = 0;
                                    } else if (incidentCount <= 5){
                                        riskScore = 25;
                                    } else if (incidentCount <= 15){
                                        riskScore = 45;
                                    } else if (incidentCount <= 30){
                                        riskScore = 65;
                                    } else{
                                        riskScore = 85;
                                    }

                                    AppState.MapData.updateZoneRisk(zone.id, riskScore);

                                    AppState.MapData.getAllMarkers()
                                        .filter(marker =>
                                            marker.id.startsWith(`geofence-${zone.id}-piracy-`)
                                        )
                                        .forEach(marker =>
                                            AppState.MapData.removeMarker(marker.id)
                                        );

                                    const markerDataList = incidents.map((incident) => ({
                                        id: `geofence-${zone.id}-piracy-${incident.incident_id}`,
                                        lat: Number(incident.latitude),
                                        lon: Number(incident.longitude),
                                        mgrs: incident.grid,
                                        timestamp: Date.now(),
                                        ownerRouteId: "default",
                                        name: "Piracy Incident"
                                    }));

                                    AppState.MapData.addMarkers(markerDataList);
                                }}
                            >
                                <LightbulbIcon />
                            </IconButton>

                            <IconButton
                                title="Pan to geofence"
                                onClick={() => {AppState.MapData.goToFeatureGroup([zone.id]);}}
                            >
                                <GpsFixedIcon />
                            </IconButton>
                            <IconButton
                                title={zone.hidden ? "Activate geofence" : "Deactivate geofence"}
                                onClick={() => {
                                    AppState.MapData.toggleZoneVisibility(zone.id);
                                }}
                            >
                                {zone.hidden
                                    ? <RadioButtonUncheckedIcon />
                                    : <RadioButtonCheckedIcon />
                                }
                            </IconButton>
                        </Box>
                    </Box>
                ))
            )}
        </Box>
    );
}