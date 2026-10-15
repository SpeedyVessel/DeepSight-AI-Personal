import { Box, Button, Collapse, IconButton, List, ListItem, ListSubheader, Paper, Stack, Typography } from "@mui/material";
import { useCallback, useEffect, useMemo, useRef } from "react";
import NewRouteDialog, { NewRouteDialogEventSource } from "./NewRouteDialog";
import RPMarker from "./RPMarker";
import { useDataStoreValue } from "../../DataStore";
import { EditableTypography } from "../../../MiscElements";
import { BatchPrediction, Delete, GpsFixed, RadioButtonChecked, RadioButtonUnchecked } from "@mui/icons-material";

// Component for the route planner, which is the main content of the navigation sidebar. 
// Shows a list of routes, each of which can be expanded to show the markers in that route. 
// Also has a button to create a new route, which opens the NewRouteDialog.
export default function RoutePlanner() {
    const nrDialogOpen = useDataStoreValue('Navigation', s => s.newRouteDialogOpen);
    const routes = useDataStoreValue('Navigation', s => s.routes);
    const currentRouteIndex = useDataStoreValue('Navigation', s => s.openRouteIndex);
    const markers = useDataStoreValue('MapData', m => m.markers);
    const lastAutoPannedRouteIdRef = useRef<string | undefined>(undefined);

    // group markers by their owner route ID for easy lookup when rendering routes.
    const sortedMarkers = useMemo(() => Map.groupBy(markers,([,marker]) => marker.ownerRouteId), [markers])
    const activeRouteId = currentRouteIndex >= 0 ? routes[currentRouteIndex]?.routeId : undefined;

    // Callback for when the NewRouteDialog is closed. If the dialog was closed by clicking the 'Create' button, this will attempt to create a new route 
    // with the given name. Returning a string renders it as an error in the dialog.
    const onNrDialogClose = useCallback((source: NewRouteDialogEventSource, routeName?: string): string | void => {
        if(source === NewRouteDialogEventSource.Cancel) return AppState.Navigation.setNewRouteDialogOpen(false);
        const error = AppState.Navigation.addRoute(routeName ?? "", true);
        if(error) return error as string;
        return AppState.Navigation.setNewRouteDialogOpen(false)
    }, []);

    // Helper function to get the list of markers for a given route ID, rendered as RPMarker components. 
    // If there are no markers for the route, returns a message indicating so.
    const getMarkerListForRoute = useCallback((routeId: string) => {
        const routeMarkers = sortedMarkers.get(routeId);
        if(!routeMarkers || routeMarkers.length === 0) return (
            <ListItem sx={{pl: 4}} dense key={`${routeId}-empty`}>
                <Typography sx={{pl: 4, fontStyle: 'italic'}}>No markers for this route yet!</Typography>
            </ListItem>
        );

        // AI-detected bugfix: index-based keys can make removals look like state/index corruption.
        return routeMarkers.map(([, marker]) => (
            <ListItem sx={{pl: 4}} dense key={marker.id}>
                <RPMarker marker={marker} onRequestRemove={(m) => { 
                        console.log("Requesting removal of marker with id " + m.id);
                        AppState.MapData.removeMarker(m.id);
                    }} />
            </ListItem>
        ));
    }, [sortedMarkers]);

    // Render lines between successive markers in the same route. 
    // This is done in a useEffect because it involves calling imperative functions on the MapData store, and we want to avoid doing that during render.
    useEffect(() => {
        for(const currentMarkers of sortedMarkers) {
            const routeId = currentMarkers[0];
            if(routeId === 'default') continue;
            const markerIds = currentMarkers[1].map(([, marker]) => marker.id);
            if(markerIds.length < 2) continue;
            //AI fix-use route ids as stable line ids
            if(!AppState.MapData.connectMarkers(markerIds, routeId)) {
                console.log("Failed to connect markers with ids " + markerIds.join(", "));
            }
        }
    }, [sortedMarkers])

    // AI-generated fix: panning has to happen in a side effect and not in a data store to 
    // give the map a chance to update itself after visibility changes. The way this works is that
    // when the active route changes (which we need the ref to compare with), we pan to it. This means
    // that data store updates to the openRouteIndex (like from the dropdown in the overlay) can 
    // trigger panning as well, which is a nice bonus, though it feels like a coping mechanism for not
    // having a more direct 'react ran effects for the data store change' callback mechanism like you get
    // with useEffect in components.
    useEffect(() => {
        if(activeRouteId === lastAutoPannedRouteIdRef.current) {
            return;
        }

        lastAutoPannedRouteIdRef.current = activeRouteId;
        if(!activeRouteId) {
            return;
        }

        const markerIds = sortedMarkers.get(activeRouteId)?.map(([, marker]) => marker.id) ?? [];
        if(markerIds.length === 0) {
            return;
        }

        AppState.MapData.goToFeatureGroup(markerIds);
    }, [activeRouteId, sortedMarkers]);

    useEffect(() => {
        AppState.MapData.isolateRoute(activeRouteId);
    }, [activeRouteId]);

    //AI-Generated fix: actually evaluate the route.
    const onEvaluateRoute = useCallback((routeId: string) => {
        const route = routes.find(r => r.routeId === routeId);
        if(!route) return;
        const markerIds = sortedMarkers.get(routeId)?.map(([, marker]) => marker.id) ?? [];
        if(markerIds.length === 0) {
            console.log("No markers in route, skipping evaluation");
            return;
        }
        AppState.Chat.newRouteChat(route.routeId, route.routeName);
    }, [sortedMarkers, routes]);

    // Pans the route into view.
    const onPanToRoute = useCallback((routeId: string, routeIdx: number) => {
        const markerIds = sortedMarkers.get(routeId)?.map(([, marker]) => marker.id) ?? [];
        if(markerIds.length === 0) return;
        AppState.MapData.goToFeatureGroup(markerIds);
        if(currentRouteIndex !== -1) { // select the route iff another route is selected
            AppState.Navigation.setActiveRoute(routeId);
        }
    }, [sortedMarkers]);

    return (
        <Paper elevation={4} sx={{width: '100%', height: '100%', padding: 2}}>
            <Stack spacing={1}>
                <Stack direction={"row"} justifyContent={"space-around"}>
                    <Button variant="contained" onClick={() => AppState.Navigation.setNewRouteDialogOpen(true)} title="Create New Route">
                        New Route
                    </Button>
                    { nrDialogOpen && <NewRouteDialog onAction={onNrDialogClose}/> }
                </Stack>
                <Paper elevation={5} sx={{width: '100%', height: '100%'}}>
                    <List sx={{width: '100%', maxHeight: '80vh'}} dense>
                        {routes.flatMap((route, routeIndex) => {
                            return [
                                (
                                    <ListSubheader  key={`route-header-${route.routeId}`} 
                                                    sx={{cursor: 'default', backgroundColor: 'inherit'}}>
                                        <Box sx={{display: 'flex', alignItems: 'center', gap: 1, width: '100%', flexDirection: 'row', minWidth: 0}}>
                                            <EditableTypography onTextChange={v => {AppState.Navigation.setRouteName(route.routeId, v)}} 
                                                            variant="subtitle1"
                                                            sx={{flex: '0 0 auto', textOverflow: 'ellipsis'}}>
                                            {route.routeName}
                                            </EditableTypography>
                                            <Box sx={{display: 'flex', flexGrow: '1', minWidth: 0, alignItems: 'center', gap: 1, justifyContent: 'flex-end', flexDirection: 'row'}}>
                                                <IconButton title="Delete Route" onClick={() => AppState.Navigation.removeRoute(route.routeId)}>
                                                    <Delete/>
                                                </IconButton>
                                                <IconButton title="Evaluate Route" onClick={() => onEvaluateRoute(route.routeId)}>
                                                    <BatchPrediction/>
                                                </IconButton>
                                                <IconButton title="Pan to route" onClick={() => onPanToRoute(route.routeId, routeIndex)}>
                                                    <GpsFixed/>
                                                </IconButton>
                                                <IconButton onClick={() => AppState.Navigation.toggleActiveRoute(route.routeId)} title="Activate Route">
                                                    {routeIndex === currentRouteIndex ? <RadioButtonChecked/> : <RadioButtonUnchecked/>}
                                                </IconButton>
                                            </Box>
                                        </Box>
                                    </ListSubheader>
                                ),
                                (
                                    <Collapse key={`route-body-${route.routeId}`} in={routeIndex === currentRouteIndex}>
                                        <List disablePadding dense>
                                            {
                                                // fundamental assumption: insertion order is preserved
                                                // optimization: keying by ownerRouteId in MapData would speed this up
                                                getMarkerListForRoute(route.routeId)
                                            }
                                        </List>
                                    </Collapse>
                                )
                            ];
                        })}
                    </List>
                </Paper>
            </Stack>
        </Paper>
    )
}
