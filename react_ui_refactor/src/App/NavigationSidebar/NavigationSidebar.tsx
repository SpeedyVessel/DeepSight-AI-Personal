import { useEffect, useState } from "react";
import { Sidebar, SidebarDirection } from "../../MiscElements";
import { Accordion, AccordionDetails, AccordionSummary, Box, Checkbox, FormControlLabel, FormGroup, Typography } from "@mui/material";
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { Check } from "@mui/icons-material";
import { useAppContext } from "../AppContext";
import { AppSidebar } from "../types";
import { RoutePlanner } from "./RoutePlanner";

export default function NavigationSidebar() {
    const [navSidebarOpen, setNavSidebarOpen] = useState(false);
    const AppContext = useAppContext();

    // Emits a visibility change event whenever the navSidebarOpen state changes
    useEffect(() => 
        AppContext.emit({type: 'appSidebarVisibilityChanged', sidebar: AppSidebar.Navigation, visible: navSidebarOpen}), 
    [navSidebarOpen, AppContext]);

    // Registers the command handlers
    useEffect(() => {
        return AppContext.NavigationSidebar.register({
            openSidebar: () => {
                setNavSidebarOpen(true);
                return true;
            },
            closeSidebar: () => {
                setNavSidebarOpen(false);
                return true;
            }
        });
    }, [AppContext]);

    return (
        <Sidebar open={navSidebarOpen} onCloseRequested={() => setNavSidebarOpen(false)} title="Navigation" from={SidebarDirection.Left} sx={{backgroundColor: 'tomato'}}>
            <Box sx={{minWidth: '400px'}}>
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