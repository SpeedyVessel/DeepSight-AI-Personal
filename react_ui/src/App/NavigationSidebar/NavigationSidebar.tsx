import { Sidebar, SidebarDirection } from "../../MiscElements";
import { Accordion, AccordionDetails, AccordionSummary, Box, Paper, Typography, FormControlLabel, Switch, Button, TextField, MenuItem, Checkbox } from "@mui/material";
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { RoutePlanner } from "./RoutePlanner";
import { useDataStoreValue } from "../DataStore";
import { GeofencePlanner } from "./GeofencePlanner";

// Navigation sidebar component that contains the route planner and any future navigation-related features. 
// It slides in from the left when opened, and can be closed by clicking the close button.

interface NavigationSidebarProps {
    showHeatIncidents: boolean;
    setShowHeatIncidents: (show: boolean) => void;
    heatmapDateRange: string;
    setHeatmapDateRange: (range: string) => void;
}

export default function NavigationSidebar({ showHeatIncidents, setShowHeatIncidents, heatmapDateRange, setHeatmapDateRange }: NavigationSidebarProps) {
    const navSidebarOpen = useDataStoreValue('Navigation', s => s.sidebarOpen);
    const incidentStartDate = useDataStoreValue("MapData", state => state.incidentStartDate);
    const incidentEndDate = useDataStoreValue("MapData", state => state.incidentEndDate);
    const incidentViolenceLevels = useDataStoreValue("MapData", state => state.incidentViolenceLevels);

    return (
        <Sidebar open={navSidebarOpen} onCloseRequested={() => AppState.Navigation.closeSidebar()} onExport={() => AppState.Navigation.exportData()} title="Navigation" from={SidebarDirection.Left}>
            <Box 
                sx={{
                    width: 'min(100vw, 30em)',
                }}
            >
                <Paper elevation={3} sx={{width: '100%', height: '100%', padding: 0}}>
                    {/*Can add more accordions for settings/user accounts, grid/weather/risk overlays, etc*/}
                    <Box
                        sx={{
                            p: 2,
                            display: "flex",
                            flexDirection: "column",
                            gap: 1.5,
                        }}
                    >
                        <Typography variant="subtitle1">
                            Incident Date Filter
                        </Typography>

                        <Box
                            sx={{
                                display: "flex",
                                gap: 1.5,
                            }}
                        >
                            <TextField
                                //Displays HTML date selectors
                                type="date"
                                size="small"
                                label="Start Date"
                                value={incidentStartDate}
                                //When data changes, the selected date is saved into the global map state
                                onChange={(e) =>
                                    AppState.MapData.setIncidentStartDate(
                                        e.target.value
                                    )
                                }
                                InputLabelProps={{
                                    shrink: true,
                                }}
                                fullWidth
                            />

                            <TextField
                                type="date"
                                size="small"
                                label="End Date"
                                value={incidentEndDate}
                                onChange={(e) =>
                                    AppState.MapData.setIncidentEndDate(
                                        e.target.value
                                    )
                                }
                                InputLabelProps={{
                                    shrink: true,
                                }}
                                fullWidth
                            />
                        </Box>

                        {/*Only displays if user left end date blank*/}
                        {!incidentEndDate && (
                            <Typography
                                variant="caption"
                                sx={{ opacity: 0.7 }}
                            >
                                End date defaults to today
                            </Typography>
                        )}
                    </Box>
                    <Box
                        sx={{
                            px: 2,
                            pb: 1,
                        }}
                    >
                        <Typography
                            variant="subtitle2"
                            sx={{ mb: 0.5 }}
                        >
                            Severity
                        </Typography>

                        <Box
                            sx={{
                                display: "flex",
                                flexWrap: "wrap",
                                gap: 0.5,
                            }}
                        >
                            {[
                                "none",
                                "threatened",
                                "minor",
                                "serious"
                            //Loops through those four values and automatically creates a checkbox for each
                            ].map((level) => (
                                <FormControlLabel
                                    key={level}
                                    control={
                                        <Checkbox
                                            //If a value is checked, its stored in incidentViolenceLevels
                                            checked={incidentViolenceLevels.includes(level)}
                                            onChange={(e) => {
                                                let nextLevels =
                                                    [...incidentViolenceLevels];
                                                
                                                //If the user checks a box, that severity level is added to the selected list
                                                if (e.target.checked) {
                                                    nextLevels.push(level);

                                                //If the user unchecks a severity, it is removed from the list
                                                } else {
                                                    nextLevels =
                                                        nextLevels.filter(
                                                            value => value !== level
                                                        );
                                                }
                                                

                                                //Mapdata then saves the updated selection back into the shared state
                                                AppState.MapData
                                                    .setIncidentViolenceLevels(
                                                        nextLevels
                                                    );
                                            }}
                                        />
                                    }
                                    label={
                                        level.charAt(0).toUpperCase() +
                                        level.slice(1)
                                    }
                                />
                            ))}
                        </Box>
                    </Box>
                    <Accordion disableGutters>
                        <AccordionSummary expandIcon={<ExpandMoreIcon />} className="hover-auto" title="Click to expand">
                            <Typography component="span">Route Planning</Typography>
                        </AccordionSummary>
                        <AccordionDetails>
                            <RoutePlanner />
                        </AccordionDetails>
                    </Accordion>
                    <Accordion disableGutters>
                        <AccordionSummary
                            expandIcon={<ExpandMoreIcon />}
                            className="hover-auto"
                            title="Click to expand"
                        >
                            <Typography component="span">Geofence Planning</Typography>
                        </AccordionSummary>

                        <AccordionDetails>
                            <Typography>
                                <GeofencePlanner />
                            </Typography>
                        </AccordionDetails>
                    </Accordion>
                    <Button
                        variant="outlined"
                        onClick={() => AppState.MapData.removeFreeMarkers()}
                    >
                        DELETE ALL MARKERS
                    </Button>
                    <Accordion disableGutters>
                        <AccordionSummary expandIcon={<ExpandMoreIcon />} className="hover-auto" title="Click to expand">
                            <Typography component="span">Heatmap Visibility</Typography>
                        </AccordionSummary>
                        <AccordionDetails>
                            <FormControlLabel
                                control={
                                    <Switch
                                        checked={showHeatIncidents}
                                        onChange={(event) =>
                                            setShowHeatIncidents(event.target.checked)
                                        }
                                    />
                                }
                                label="Show heatmap"
                            />
                        </AccordionDetails>
                    </Accordion>
                </Paper>
            </Box>
            
        </Sidebar>
    )
}

