import { useEffect, useState } from "react";
import { Sidebar, SidebarDirection } from "../../MiscElements";
import { Accordion, AccordionDetails, AccordionSummary, Box, Checkbox, FormControlLabel, FormGroup, Paper, Typography } from "@mui/material";
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { Check } from "@mui/icons-material";
import { useAppContext } from "../AppContext";
import { AppSidebar } from "../types";
import { RoutePlanner } from "./RoutePlanner";
import { useDataStoreValue } from "../DataStore";

// Navigation sidebar component that contains the route planner and any future navigation-related features. 
// It slides in from the left when opened, and can be closed by clicking the close button.
export default function NavigationSidebar() {
    const navSidebarOpen = useDataStoreValue('Navigation', s => s.sidebarOpen);

    return (
        <Sidebar open={navSidebarOpen} onCloseRequested={() => AppState.Navigation.closeSidebar()} title="Navigation" from={SidebarDirection.Left}>
            <Box sx={{width: 'min(100vw, 30em)'}}>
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
                </Paper>
            </Box>
        </Sidebar>
    )
}