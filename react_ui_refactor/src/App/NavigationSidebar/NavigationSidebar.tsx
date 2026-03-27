import { useEffect, useState } from "react";
import { Sidebar, SidebarDirection } from "../../MiscElements";
import { Accordion, AccordionDetails, AccordionSummary, Box, Checkbox, FormControlLabel, FormGroup, Typography } from "@mui/material";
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
                <Accordion disableGutters>
                    <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                    <Typography component="span">Overlays</Typography>
                    </AccordionSummary>
                    <AccordionDetails>
                        <FormGroup>
                            <FormControlLabel control={<Checkbox />} label="Grid" />
                            <FormControlLabel control={<Checkbox />} label="Weather" />
                            <FormControlLabel control={<Checkbox />} label="Risk" />
                        </FormGroup>
                    </AccordionDetails>
                </Accordion>
                <Accordion disableGutters>
                    <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                    <Typography component="span">Route Planning</Typography>
                    </AccordionSummary>
                    <AccordionDetails>
                        <RoutePlanner />
                    </AccordionDetails>
                </Accordion>
                <Accordion disableGutters>
                    <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                    <Typography component="span">Account</Typography>
                    </AccordionSummary>
                    <AccordionDetails>
                    </AccordionDetails>
                </Accordion>
            </Box>
        </Sidebar>
    )
}