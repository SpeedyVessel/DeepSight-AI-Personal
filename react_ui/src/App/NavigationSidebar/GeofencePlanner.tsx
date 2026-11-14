import { Box, Button, IconButton, Typography, Dialog, DialogTitle, DialogContent, DialogActions, TextField, MenuItem } from "@mui/material";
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
    const [nameDialogOpen, setNameDialogOpen] = useState(false);
    const [pendingGeofenceName, setPendingGeofenceName] = useState("");

    useEffect(() => {
        //Creates a small handler function, so the sidebar exits drawing mode after polygon is completed
        const finished = () => setDrawingActive(false);
        //Registers a browser event listener
        window.addEventListener("geofenceDrawingFinished", finished);
        //When component unmounts, it removes the event listener so you do not end up with duplicate or stale handlers
        return () => {
            window.removeEventListener("geofenceDrawingFinished", finished);
        };
    }, []);
    const startGeofenceDrawing = () => {
        const name = pendingGeofenceName.trim();

        if (!name) {
            return;
        }

        window.dispatchEvent(
            new CustomEvent("startGeofenceDrawing", {
                detail: {
                    name
                }
            })
        );

        setNameDialogOpen(false);
        setDrawingActive(true);
        setPendingGeofenceName("");
    };
    return (
        <Box>
            <Button 
                //Uses a ternary operator to change the UI button style depending on if the drawing state is active
                variant={drawingActive ? "outlined" : "contained"}
                onClick={() => {
                    //Checks if the user is already drawing a geofence, if true the button acts as a cancel button
                    if (drawingActive){
                        //Broadcasts the custom even, which OpenLayersTest listener will receives and call abortDrawing
                        window.dispatchEvent(new CustomEvent("cancelGeofenceDrawing"));
                        //Updates sidebar state so it no longer things drawing is active
                        setDrawingActive(false);
                    //If drawing was not already active, the button starts a new geofence
                    } else{
                        setNameDialogOpen(true);
                    }
                }}
            >
                {drawingActive ? "CANCEL GEOFENCE" : "NEW GEOFENCE"}
            </Button>
            <Dialog
                open={nameDialogOpen}
                onClose={() => {
                    setNameDialogOpen(false);
                    setPendingGeofenceName("");
                }}
            >
                <DialogTitle>New Geofence</DialogTitle>

                <DialogContent>
                    <TextField
                        autoFocus
                        fullWidth
                        label="Geofence Name"
                        value={pendingGeofenceName}
                        onChange={(e) => setPendingGeofenceName(e.target.value)}
                        onKeyDown={(e) => {
                            if (e.key === "Enter") {
                                e.preventDefault();
                                e.stopPropagation();
                                startGeofenceDrawing();
                            }
                        }}
                        sx={{ mt: 1 }}
                    />
                </DialogContent>

                <DialogActions>
                    <Button
                        onClick={() => {
                            setNameDialogOpen(false);
                            setPendingGeofenceName("");
                        }}
                    >
                        Cancel
                    </Button>

                    <Button
                        disabled={!pendingGeofenceName.trim()}
                        onClick={startGeofenceDrawing}
                    >
                        Create
                    </Button>
                </DialogActions>
            </Dialog>
            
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
                //Lists all geofences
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
                                //When clicked, calls remozeZone method for that specific zone ID
                                onClick={() => AppState.MapData.removeZone(zone.id)}
                            >
                                <DeleteIcon />
                            </IconButton>

                            <IconButton
                                title="Evaluate geofence"
                                //Makes the click handler asynchronous because it has to wait for the backend API response
                                onClick={async () => {
                                    if (zone.hidden) {
                                        AppState.MapData.toggleZoneVisibility(zone.id);
                                    }
                                    //Calls API helper and sends pokygon coordinates for this zone
                                    const allIncidents =
                                        await globalThis.Endpoint.getPiracyIncidentsInGeofence(
                                            zone.coordinates
                                        );

                                    console.log(
                                        "GEOFENCE:",
                                        zone.id,
                                        zone.coordinates
                                    );

                                    console.log(
                                        "RAW GEOFENCE INCIDENTS:",
                                        allIncidents.map((incident) => ({
                                            id: incident.incident_id,
                                            lat: incident.latitude,
                                            lon: incident.longitude,
                                        }))
                                    );
                                    const incidents =
                                        AppState.MapData.filterIncidentsByDate(
                                            allIncidents
                                        );

                                    console.log(
                                        "FILTERED GEOFENCE INCIDENTS:",
                                        incidents.map((incident) => ({
                                            id: incident.incident_id,
                                            lat: incident.latitude,
                                            lon: incident.longitude,
                                        }))
                                    );
                                    console.log(
                                        "All geofence incidents:",
                                        allIncidents.length
                                    );

                                    console.log(
                                        "Filtered geofence incidents:",
                                        incidents.length
                                    );

                                    const oldGeofenceMarkers =
                                        AppState.MapData.getAllMarkers().filter(
                                            marker =>
                                                marker.id.startsWith(
                                                    `geofence-${zone.id}-piracy-`
                                                )
                                        );

                                    console.log(
                                        "Removing old geofence markers:",
                                        oldGeofenceMarkers.length
                                    );

                                    oldGeofenceMarkers.forEach(marker =>
                                        AppState.MapData.removeMarker(marker.id)
                                    );
                                    //Counts how many incidents were returned inside the geofence
                                    const incidentCount = incidents.length;
                                    //Creates a risk-score variable
                                    let riskScore = 0;
                                    //Determines risk score based on how many incidents are inside the geofence
                                    if (incidentCount === 0){
                                        riskScore = 0;
                                    } else if (incidentCount <= 5){
                                        riskScore = 20;
                                    } else if (incidentCount <= 15){
                                        riskScore = 40;
                                    } else if (incidentCount <= 30){
                                        riskScore = 60;
                                    } else{
                                        riskScore = 75;
                                    }
                                    
                                    for (const incident of incidents){
                                        const threat = String(incident.threat_level ?? "").toLowerCase();
                                        const violence = String(incident.violence_level ?? "").toLowerCase();

                                        if (threat.includes("high")){
                                            riskScore += 3;
                                        } else if (threat.includes("medium")){
                                            riskScore += 1;
                                        }

                                        if (violence.includes("severe") || violence.includes("high")){
                                            riskScore += 3;
                                        } else if (violence.includes("moderate") || violence.includes("medium")){
                                            riskScore += 1
                                        }

                                        riskScore += Math.min(Number(incident.deaths ?? 0) * 2, 10);
                                        riskScore += Math.min(Number(incident.injuries ?? 0), 5);
                                    }

                                    riskScore = Math.min(riskScore, 100);
                                    //Stores the newly calculated risk score back into the zone in map state
                                    AppState.MapData.updateZoneRisk(zone.id, riskScore);
                                    
                                    //Retrieves all current markers from the map store
                                    AppState.MapData.getAllMarkers()
                                        //Filters the markers down to only those generated for this particular geofence
                                        .filter(marker =>
                                            marker.id.startsWith(`geofence-${zone.id}-piracy-`)
                                        )
                                        //Deletes old markers incase the user evaluate the same geofence multiple times
                                        .forEach(marker =>
                                            AppState.MapData.removeMarker(marker.id)
                                        );
                                    //Transforms every returned piracy incident into a MarkerData object usable by the map
                                    const markerDataList = incidents.map((incident) => ({
                                        id: `geofence-${zone.id}-piracy-${incident.incident_id}`,
                                        lat: Number(incident.latitude),
                                        lon: Number(incident.longitude),
                                        mgrs: incident.grid,
                                        timestamp: Date.now(),
                                        ownerRouteId: "default",
                                        name: "Piracy Incident",

                                        piracyIncident: incident
                                    }));
                                    //Adds all the newly created piracy markers into the map state at once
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