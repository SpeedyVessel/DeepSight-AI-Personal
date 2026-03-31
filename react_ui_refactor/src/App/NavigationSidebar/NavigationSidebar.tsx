import { useEffect, useState } from "react";
import { Sidebar, SidebarDirection } from "../../MiscElements";
import { Accordion, AccordionDetails, AccordionSummary, Box, Checkbox, FormControlLabel, FormGroup, Paper, Typography } from "@mui/material";
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { Check } from "@mui/icons-material";
import { useAppContext } from "../AppContext";
import { AppSidebar } from "../types";
import { RoutePlanner } from "./RoutePlanner";
import { useDataStoreValue } from "../DataStore";

export default function NavigationSidebar() {
    const navSidebarOpen = useDataStoreValue('Navigation', s => s.sidebarOpen);

    return (
        <Sidebar open={navSidebarOpen} onCloseRequested={() => AppState.Navigation.closeSidebar()} title="Navigation" from={SidebarDirection.Left}>
            <Box sx={{width: '20vw'}}>
                <Paper elevation={3} sx={{width: '100%', height: '100%', padding: 0}}>
                    {/*Can add more accordions for settings/user accounts, grid/weather/risk overlays, etc*/}
                    <Accordion disableGutters>
                        <AccordionSummary expandIcon={<ExpandMoreIcon />} className="hover-auto">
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