import { Box, Button, Collapse, List, ListItem, ListSubheader, Stack } from "@mui/material";
import { useCallback, useState } from "react";
import NewRouteDialog, { NewRouteDialogEventSource } from "./NewRouteDialog";
import RPMarker from "./RPMarker";
import { useDataStoreValue } from "../../DataStore";

export default function RoutePlanner() {
    const nrDialogOpen = useDataStoreValue('Navigation', s => s.newRouteDialogOpen);
    const routes = useDataStoreValue('Navigation', s => s.routes);
    const openIndex = useDataStoreValue('Navigation', s => s.openRouteIndex);
    const markers = useDataStoreValue('MapData', m => m.markers);

    const onNrDialogClose = useCallback((source: NewRouteDialogEventSource, routeName?: string): string | void => {
        if(source === NewRouteDialogEventSource.Cancel) return AppState.Navigation.setNewRouteDialogOpen(false);
        const error = AppState.Navigation.addRoute(routeName ?? "", true);
        if(error) return error as string;
        return AppState.Navigation.setNewRouteDialogOpen(false)
    }, []);

    return (
        <Stack spacing={1}>
            <Stack direction={"row"} justifyContent={"space-around"}>
                <Button>Collapse All</Button>
                <Button variant="contained" onClick={() => AppState.Navigation.setNewRouteDialogOpen(true)}>New Route</Button>
                { nrDialogOpen && <NewRouteDialog onAction={onNrDialogClose}/> }
            </Stack>
            <List sx={{width: '100%', maxHeight: '80vh'}} dense>
                {routes.flatMap((route, routeIndex) => {
                    return [
                        (
                            <ListSubheader key={routeIndex} sx={{cursor: 'default'}} onClick={() => AppState.Navigation.toggleActiveRoute(route.routeId)}>
                                {route.routeName}
                            </ListSubheader>
                        ),
                        (<Collapse key={routeIndex} in={routeIndex === openIndex}>
                            <List disablePadding dense>
                                {
                                    // fundamental assumption: insertion order is preserved
                                    // optimization: keying by ownerRouteId in MapData would speed this up
                                    // doing a temporary Map.groupBy is another approach
                                    Array.from(markers, ([, marker]) => { 
                                        if(marker.ownerRouteId !== route.routeId) return null;
                                        return (
                                            <ListItem sx={{pl: 4}} dense>
                                                <RPMarker marker={marker} onRequestRemove={(m) => {
                                                    AppState.MapData.removeMarker(m.id);
                                                }}></RPMarker>
                                            </ListItem>
                                        )
                                    })
                                }
                            </List>
                        </Collapse>)
                    ];
                })}
            </List>
        </Stack>
    )
}