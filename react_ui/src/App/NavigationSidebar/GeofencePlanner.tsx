import { Box, Button, IconButton, Typography } from "@mui/material";
import DeleteIcon from "@mui/icons-material/Delete";
import LightbulbIcon from "@mui/icons-material/Lightbulb";
import GpsFixedIcon from "@mui/icons-material/GpsFixed";
import { useDataStoreValue } from "../DataStore";
import { useEffect, useState } from "react";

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
                                onClick={() => {console.log("Evaluate geofence:", zone.id);}}
                            >
                                <LightbulbIcon />
                            </IconButton>

                            <IconButton
                                title="Pan to geofence"
                                onClick={() => {AppState.MapData.goToFeatureGroup([zone.id]);}}
                            >
                                <GpsFixedIcon />
                            </IconButton>
                        </Box>
                    </Box>
                ))
            )}
        </Box>
    );
}