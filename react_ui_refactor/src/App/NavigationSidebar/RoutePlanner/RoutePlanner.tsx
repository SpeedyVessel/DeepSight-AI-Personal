import { Box, Button, Collapse, List, ListItem, ListSubheader, Stack } from "@mui/material";
import { useCallback, useState } from "react";
import NewRouteDialog, { NewRouteDialogEventSource } from "./NewRouteDialog";
import { MarkerFeature } from "../../../Map";
import RPMarker from "./RPMarker";

interface Route {
    routeName: string;
    markers: MarkerFeature[];
    open: boolean;
}

export default function RoutePlanner() {
    const [nrDialogOpen, setNrDialogOpen] = useState(false);
    const [routes, setRoutes] = useState<Route[]>([])
    const [openIndex, setOpenIndex] = useState(-1);

    const onNrDialogClose = useCallback((source: NewRouteDialogEventSource, routeName?: string): string | void => {
        if(source === NewRouteDialogEventSource.Cancel) return setNrDialogOpen(false);
        if(!routeName) return "Route name can't be blank!";

        if(routes.find(v => v.routeName === routeName)) return "Route with name already exists!";
        
        const newIndex = routes.length;
        const testRoute: Route = {
            routeName: routeName,
            open: true,
            markers: [
                {id: "anid", lonLat: [0,0], mgrs: 'asdf', name: 'Marker 0', type: 'marker'},
                {id: "anid2", lonLat: [0,0], mgrs: 'asdf', name: 'Marker 1', type: 'marker'},
                {id: "anid3", lonLat: [0,0], mgrs: 'asdf', name: 'Marker 2', type: 'marker'}
            ]
        }
        setRoutes([...routes, testRoute]);
        setOpenIndex(newIndex);
        return setNrDialogOpen(false);
    }, [nrDialogOpen, routes, openIndex]);

    return (
        <Stack spacing={1}>
            <Stack direction={"row"} justifyContent={"space-around"}>
                <Button>Collapse All</Button>
                <Button variant="contained" onClick={() => setNrDialogOpen(true)}>New Route</Button>
                { nrDialogOpen && <NewRouteDialog onAction={onNrDialogClose}/> }
            </Stack>
            <List sx={{width: '100%', maxHeight: '80vh'}} dense>
                {routes.flatMap((route, routeIndex) => {
                    return [
                        (<ListSubheader sx={{cursor: 'default'}} onClick={() => setOpenIndex(routeIndex === openIndex ? -1 : routeIndex)}>{route.routeName}</ListSubheader>),
                        (<Collapse in={routeIndex === openIndex}>
                            <List disablePadding dense>
                                { route.markers.map((marker, markerIndex) => {
                                    return (
                                        <ListItem sx={{pl: 4}} dense>
                                            <RPMarker marker={marker} onRequestRemove={(m) => {
                                                route.markers.splice(markerIndex, 1);
                                                setRoutes([...routes]);
                                            }}></RPMarker>
                                        </ListItem>)
                                })}
                            </List>
                        </Collapse>)
                    ];
                })}
            </List>
        </Stack>
    )
}