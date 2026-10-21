import { Sidebar, SidebarDirection } from "../../MiscElements";
import { Accordion, AccordionDetails, AccordionSummary, Box, Paper, Typography, FormControlLabel, Switch, Button } from "@mui/material";
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { RoutePlanner } from "./RoutePlanner";
import { useDataStoreValue } from "../DataStore";
import { GeofencePlanner } from "./GeofencePlanner";

// Navigation sidebar component that contains the route planner and any future navigation-related features. 
// It slides in from the left when opened, and can be closed by clicking the close button.

interface NavigationSidebarProps {
    showHeatIncidents: boolean;
    setShowHeatIncidents: (show: boolean) => void;
}

export default function NavigationSidebar({ showHeatIncidents, setShowHeatIncidents }: NavigationSidebarProps) {
    const navSidebarOpen = useDataStoreValue('Navigation', s => s.sidebarOpen);

    return (
        <Sidebar open={navSidebarOpen} onCloseRequested={() => AppState.Navigation.closeSidebar()} onExport={() => AppState.Navigation.exportData()} title="Navigation" from={SidebarDirection.Left}>
            <Box 
                sx={{
                    width: 'min(100vw, 30em)',
                }}
            >
                <Paper elevation={3} sx={{width: '100%', height: '100%', padding: 0}}>
                    {/*Can add more accordions for settings/user accounts, grid/weather/risk overlays, etc*/}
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
                            <Typography component="span">Heatmap Visability</Typography>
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

