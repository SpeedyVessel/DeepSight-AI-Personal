import { DataStoreBase, StateInterfaceBase, useDataStoreValue } from "../DataStore";
import type { LineData, MarkerData, ZoneData } from "../types";
import * as mgrs from 'mgrs';
import { GoToFeatureGroupRequest, GoToRequest } from "./types";
import App from "../App";

// MapDataStore is the canonical source of truth for map entities.
// OpenLayers layers mirror this state but do not own it.
export interface MapDataState extends StateInterfaceBase {
    markers: ReadonlyMap<string, MarkerData>;
    zones: ReadonlyMap<string, ZoneData>;
    lines: ReadonlyMap<string, LineData>;
    selectedMarkerId?: string;
    goToRequest?: GoToRequest;
    goToFeatureGroupRequest?: GoToFeatureGroupRequest;
}

export function useMapData<DataType>(selector: (state: MapDataState) => DataType): DataType {
    return useDataStoreValue("MapData", selector);
}

export interface MapMarkerAddedEvent {
    type: "markerAdded";
    marker: MarkerData;
}

export interface MapMarkerRemovedEvent {
    type: "markerRemoved";
    marker: MarkerData;
}

export interface MapMarkersClearedEvent {
    type: "markersCleared";
    markerIds: readonly string[];
}

export interface MapDataEventMap {
    'markerAdded': MapMarkerAddedEvent;
    'markerRemoved': MapMarkerRemovedEvent;
    'markersCleared': MapMarkersClearedEvent;
}

export interface MapDataState extends StateInterfaceBase {
    markers: ReadonlyMap<string, MarkerData>;
    zones: ReadonlyMap<string, ZoneData>;
    lines: ReadonlyMap<string, LineData>;
    incidents: readonly { id: string; lat: number; lon: number; parentMarkerId: string; ownerRouteId: string; }[]; // NEW
    incidentStartDate: string;
    incidentEndDate: string;
    incidentViolenceLevels: string[];
    selectedMarkerId?: string;
    goToRequest?: GoToRequest;
    goToFeatureGroupRequest?: GoToFeatureGroupRequest;
}

// Shared immutable empty maps. Reusing these avoids unnecessary allocations
// whenever a collection is fully cleared.
const EMPTY_MARKERS: ReadonlyMap<string, MarkerData> = new Map();
const EMPTY_ZONES: ReadonlyMap<string, ZoneData> = new Map();
const EMPTY_LINES: ReadonlyMap<string, LineData> = new Map();
const EMPTY_INCIDENTS: readonly { id: string; lat: number; lon: number; parentMarkerId: string; ownerRouteId: string; }[] = []; // NEW

export class MapDataStore extends DataStoreBase<MapDataState, MapDataEventMap> {
    private constructor() {
        super({ name: "MapData",
            markers: EMPTY_MARKERS,
            zones: EMPTY_ZONES,
            lines: EMPTY_LINES,
            incidents: EMPTY_INCIDENTS,
            incidentStartDate: "",
            incidentEndDate: "",
            incidentViolenceLevels: ["none", "threatened", "minor", "serious"] });
    }

    // AI-generated helper: If Navigation is filtering to a single route, entities from other routes are hidden.
    private isHiddenForVisibleRoute = (routeId: "default" | string): boolean => {
        const visibleRouteId = AppState.Navigation.getVisibleRouteId();
        return visibleRouteId ? visibleRouteId !== routeId : false;
    };

    // Lines inherit route ownership from their first marker.
    private getLineRouteId = (lineData: LineData, markers: ReadonlyMap<string, MarkerData>): "default" | string | null => {
        if (lineData.markerIds.length < 2) {
            return null;
        }

        const firstMarkerId = lineData.markerIds[0];
        const marker = markers.get(firstMarkerId);
        if (!marker) {
            return null;
        }

        return marker.ownerRouteId;
    };

    // AI fix: Prevent unnecessary line rewrites when marker paths are unchanged.
    private areMarkerIdsEqual = (left: readonly string[], right: readonly string[]): boolean => {
        if (left.length !== right.length) {
            return false;
        }

        for (let i = 0; i < left.length; i += 1) {
            if (left[i] !== right[i]) {
                return false;
            }
        }

        return true;
    };

    // Ingests exact incident data and accumulates in state
    setIncidents = (incidentData: { id?: string; incident_id?: string; mgrs?: string; grid?: string; lat?: number; lon?: number; latitude?: number; longitude?: number }[], parentMarkerId: string, ownerRouteId: string) => {
        const parsedIncidents = incidentData.map((inc, index) => {
            try {
                let lat = inc.lat ?? inc.latitude;
                let lon = inc.lon ?? inc.longitude;
                
                // Fallback to MGRS if exact lat/lon isn't provided
                if (lat == null || lon == null) {
                    const incidentGrid = inc.mgrs ?? inc.grid;

                    if (!incidentGrid) {
                        return null;
                    }

                    [lon, lat] = mgrs.toPoint(incidentGrid);
                }
                
                return {
                    ...inc,

                    id:
                        inc.id ??
                        inc.incident_id ??
                        `${parentMarkerId}-inc-${index}`,

                    lat,
                    lon,

                    parentMarkerId,
                    ownerRouteId
                };
            } catch {
                return null; 
            }
        }).filter(Boolean) as { id: string; lat: number; lon: number; parentMarkerId: string; ownerRouteId: string; }[];

        this.updateState(state => {
            const uniqueIncidents = new globalThis.Map(state.incidents.map(i => [i.id, i]));
            parsedIncidents.forEach(i => uniqueIncidents.set(i.id, i));
            return { ...state, incidents: Array.from(uniqueIncidents.values()) };
        });
    };

    clearIncidents = () => {
        this.updateState(state => ({ ...state, incidents: EMPTY_INCIDENTS }));
    };

    //Removes only incidents that belong to a specific route
    clearIncidentsByRouteId = (routeId: string) => {
        this.updateState(state => ({
            ...state,
            //Keeps every incident whose ownerRouteId does not match the route being cleared
            incidents: state.incidents.filter(
                incident => incident.ownerRouteId !== routeId
            ),
        }));
    };
    
    setIncidentStartDate = (date: string) => {
        this.updateState(state => ({
            ...state,
            incidentStartDate: date,
        }));
    };

    setIncidentEndDate = (date: string) => {
        this.updateState(state => ({
            ...state,
            incidentEndDate: date,
        }));
    };

    setIncidentViolenceLevels = (levels: string[]) => {
        this.updateState(state => ({
            ...state,
            incidentViolenceLevels: levels,
        }));
    };

    filterIncidentsByDate = (incidents: any[]) => {
        const {
            incidentStartDate,
            incidentEndDate,
            incidentViolenceLevels
        } = this.getState();

        //Starts with no lower date boundary
        let startDate: Date | null = null;

        //If user selects a start date, that date becomes the beginning of the allowed range
        if (incidentStartDate) {
            startDate = new Date(
                `${incidentStartDate}T00:00:00Z`
            );
        }

        let endDate: Date;

        if (incidentEndDate) {
            endDate = new Date(
                `${incidentEndDate}T23:59:59.999Z`
            );
        } else {
            endDate = new Date();
        }

        //Loops through each incident and decides if it should stay on the map
        return incidents.filter((incident) => {
            if (!incident.incident_date) {
                return false;
            }

            //Converts the database date into JavaScript Date
            const incidentDate = new Date(incident.incident_date);

            if (Number.isNaN(incidentDate.getTime())) {
                return false;
            }

            if (
                startDate &&
                incidentDate < startDate
            ) {
                return false;
            }

            if (incidentDate > endDate) {
                return false;
            }

            //Takes incident's violence level, safely converts it to text, and normalizes it to lowercase
            const violenceLevel = String(incident.violence_level ?? "").toLowerCase();
            //Keeps the incidents only if its severity is currently selected
            return incidentViolenceLevels.includes(violenceLevel
            );
        });
    };

    

    // Internal helper to add marker data.
    private addMarkerData = (markerData: MarkerData): boolean => {
        const state = this.getState();
        const nextMarkers = new Map(state.markers);
        nextMarkers.set(markerData.id, {...markerData, hidden: this.isHiddenForVisibleRoute(markerData.ownerRouteId)}); // AI-generated: use helper to determine visibility
        this.setState({ ...state, markers: nextMarkers });
        this.emitEvent({ type: "markerAdded", marker: markerData });
        return true;
    };

    //Inserts a collection of map markers, each marker is stored using its unique ID and is assigned an initial visibility state based on the route it belongs to
    addMarkers = (markerDataList: MarkerData[]): boolean => {
        //Checks if there are any markers to add, if the array is empty the method does nothing. This avoids unnecessary state updates
        if (markerDataList.length === 0) {
            return true;
        }
        //Gets current map state
        const state = this.getState();
        //Creates a copy of the existing marker collection
        const nextMarkers = new Map(state.markers);

        //Loops through each marker being added
        for (const markerData of markerDataList) {
            //Adds or updates the marker using its unique ID
            nextMarkers.set(markerData.id, {
                //Copies all properties from the incoming marker and calculates whether that marker should be hidden
                ...markerData,
                hidden: this.isHiddenForVisibleRoute(markerData.ownerRouteId),
            });
        }

        //Saves the updated marker map into state
        this.setState({
            ...state,
            markers: nextMarkers,
        });

        return true;
    };

    // Adds a marker with the given data. Generates an ID and MGRS string if not provided. Emits a 'markerAdded' event on success.
    addMarker = (lat: number, lon: number, ownerRouteId: string, name?: string, mgrsText?: string, markerId?: string, timestamp?: number): boolean => {
        const markerData: MarkerData = {
            id: markerId ?? crypto.randomUUID(),
            lat,
            lon,
            mgrs: mgrsText ?? mgrs.forward([lon, lat], 5),
            ownerRouteId,
            name: name ?? "",
            timestamp: timestamp ?? Date.now(),
        };
        return this.addMarkerData(markerData);
    };


    // Removes the marker with the given ID. Also removes any lines connected to that marker. Emits a 'markerRemoved' event on success.
    // Returns false if no marker with the given ID exists.
    removeMarker = (id: string): boolean => {
        const state = this.getState();
        const marker = state.markers.get(id);
        if (!marker) {
            return false;
        }

        const nextMarkers = new Map(state.markers);
        nextMarkers.delete(id);

        const nextIncidents = state.incidents.filter(
            incident => incident.parentMarkerId !== id
        );
        // Any line touching a removed marker is removed as part of route cleanup.
        const nextLines = new Map(state.lines);
        for (const [lineId, line] of state.lines.entries()) {
            if (!line.markerIds.includes(id)) {
                continue;
            }

            // AI fix: Keep the line if at least two markers remain connected.
            const nextMarkerIds = line.markerIds.filter(markerId => markerId !== id);
            if (nextMarkerIds.length < 2) {
                nextLines.delete(lineId);
                continue;
            }

            nextLines.set(lineId, { ...line, markerIds: nextMarkerIds });
        }

        // AI fix: Clear selection if the selected marker no longer exists.
        this.setState({ ...state, markers: nextMarkers, lines: nextLines, incidents: nextIncidents, selectedMarkerId: state.selectedMarkerId === id ? undefined : state.selectedMarkerId });
        this.emitEvent({ type: "markerRemoved", marker });
        return true;
    };

    //Removes only manually placed markers while preserving route-owned markers and markers generated by geofencing
    removeFreeMarkers = (): boolean => {
        //Gets current map state
        const state = this.getState();
        //Creates a copy of all markers
        const nextMarkers = new Map(state.markers);
        const removedMarkerIds = new Set<string>();
        //Creates a flag that remembers if the currently selected marker gets deleted
        let selectedMarkerWasRemoved = false;
        //Loops through the original marker map
        for (const [markerId, marker] of state.markers) {
            //Starts calculating if the marker should count as a manually placed/free marker
            const isManualMarker =
                marker.ownerRouteId === "default" &&
                !markerId.startsWith("geofence-");
            //If the marker isn't a free/manual marker, skip it
            if (!isManualMarker) {
                continue;
            }
            //Deletes the manual marker from the copied map
            nextMarkers.delete(markerId);
            removedMarkerIds.add(markerId);
            //Check if the marker being deleted is also the currently selected marker
            if (state.selectedMarkerId === markerId) {
                selectedMarkerWasRemoved = true;
            }
        }
        const nextIncidents = state.incidents.filter(incident => !removedMarkerIds.has(incident.parentMarkerId));
        //Updates map state
        this.setState({
            ...state,
            markers: nextMarkers,
            incidents: nextIncidents,
            selectedMarkerId: selectedMarkerWasRemoved
                ? undefined
                : state.selectedMarkerId,
        });

        return true;
    };

    // Gets all markers associated with a given route ID. Returns an empty array if no such markers exist.
    getMarkersByRouteId = (routeId: string): readonly MarkerData[] => {
        return Array.from(this.getState().markers.values()).filter(marker => marker.ownerRouteId === routeId);
    }

    // Removes all markers and lines associated with a given route ID. Returns true on success.
    // Emits a 'markerRemoved' event for each removed marker so dependent UI can cleanup.
    removeMarkersByRouteId = (routeId: string): boolean => {
        const state = this.getState();
        const markerIdsToRemove = new Set(Array.from(state.markers.entries())
            .filter(([, marker]) => marker.ownerRouteId === routeId)
            .map(([id]) => id));
        if (markerIdsToRemove.size === 0) return true;

        let removedMarkerWasSelected = false;
        const removedMarkers: MarkerData[] = [];
        const nextMarkers = new Map(state.markers);
        for (const markerId of markerIdsToRemove) {
            const marker = nextMarkers.get(markerId);
            if (marker) removedMarkers.push(marker);
            nextMarkers.delete(markerId);
            if (state.selectedMarkerId === markerId) {
                removedMarkerWasSelected = true;
            }
        }

        // Any line touching a removed marker is removed as part of route cleanup.
        const nextLines = new Map(state.lines);
        for (const [lineId, line] of state.lines.entries()) {
            if (line.markerIds.some(markerId => markerIdsToRemove.has(markerId))) {
                nextLines.delete(lineId);
            }
        }

        const nextIncidents = state.incidents.filter(
            incident => incident.ownerRouteId !== routeId
        );
        this.setState({ ...state, markers: nextMarkers, lines: nextLines, incidents: nextIncidents, selectedMarkerId: removedMarkerWasSelected ? undefined : state.selectedMarkerId });
        for (const marker of removedMarkers) {
            this.emitEvent({ type: "markerRemoved", marker });
        }
        return true;
    }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variables 'markers'.)
    // Get the marker with the given ID, or undefined if no such marker exists.
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components
    // should use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getMarker = (id: string): Readonly<MarkerData> | undefined => {
        return this.getState().markers.get(id);
    };

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variables 'markers'.)
    // Get the list of all markers.
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components
    // should use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getAllMarkers = (): readonly Readonly<MarkerData>[] => {
        return Array.from(this.getState().markers.values());
    };

    // Clears all markers and lines. 
    // Emits a 'markersCleared' event with the list of removed marker IDs,
    // and a 'markerRemoved' event for each removed marker.
    clearMarkers = (): boolean => {
        const state = this.getState();
        const markerIds = Array.from(state.markers.keys());
        const markers = Array.from(state.markers.values())
        // AI-detected bugfix: update selectedMarkerId if the selected marker is removed
        this.setState({ ...state, markers: EMPTY_MARKERS, lines: EMPTY_LINES, incidents: EMPTY_INCIDENTS, selectedMarkerId: undefined });
        this.emitEvent({ type: "markersCleared", markerIds });
        markers.forEach(m => this.emitEvent({type: 'markerRemoved', marker: m}));
        return true;
    };

    setRouteVisibility = (routeId: string, visible: boolean): boolean => {
        const state = this.getState();
        const markers = new Map(state.markers);
        const lines = new Map(state.lines);

        for (const [markerId, marker] of markers) {
            if (marker.ownerRouteId === routeId) {
                markers.set(markerId, {
                    ...marker,
                    hidden: !visible,
                });
            }
        }

        for (const [lineId, line] of lines) {
            const lineRouteId = this.getLineRouteId(line, markers);

            if (lineRouteId === routeId) {
                lines.set(lineId, {
                    ...line,
                    hidden: !visible,
                });
            }
        }

        this.setState({
            ...state,
            markers,
            lines,
        });

        return true;
    };

    //Stores a newly created geofence in map state
    addZone = (zone: ZoneData): boolean => {
        //Gets current MapDataStore state
        const state = this.getState();
        //Creates a new copy of the current zones map
        const nextZones = new Map(state.zones);
        //Adds a new geofence to that copied map
        nextZones.set(zone.id, zone);
        //Updates the stored state, copies all existing state properties, and then replaces only the zones property with the modified copy
        this.setState({
            ...state,
            zones: nextZones,
        });

        return true;
    };

    updateZoneRisk = (id: string, riskScore: number): boolean => {
        const state = this.getState();
        const zone = state.zones.get(id);

        if (!zone) {
            return false;
        }

        const nextZones = new Map(state.zones);

        nextZones.set(id, {
            ...zone,
            riskScore,
        });

        this.setState({
            ...state,
            zones: nextZones,
        });

        return true;
    };
    // Sets the list of zones. This replaces all existing zones with the new list.
    setZones = (zones: ReadonlyMap<string, ZoneData>) => {
        const state = this.getState();
        if (state.zones === zones) {
            return;
        }
        this.setState({ ...state, zones });
    };

    //Deletes a geofence from the map and also removes any piracy markers that were generated specifically for that geofence
    removeZone = (id: string): boolean => {
        //Gets current map state
        const state = this.getState();
        //Checks if the requested zone actually exists
        if (!state.zones.has(id)) {
            return false;
        }
        //Creates a copy of the existing zone map
        const nextZones = new Map(state.zones);
        //Removes the requested geofence from that copy
        nextZones.delete(id);
        //Creates a copy of all current map markers, this is needed because removing a geofence also needs to remove the related markers
        const nextMarkers = new Map(state.markers);
        //Loops through every marker ID
        for (const markerId of nextMarkers.keys()){
            //Checks if the marker belongs to the geofence being deleted, if true deletes the matching piracy markers
            if (markerId.startsWith(`geofence-${id}-piracy-`)){
                nextMarkers.delete(markerId);
            }
        }

        //Updates the application state
        this.setState({
            ...state,
            zones: nextZones,
            markers: nextMarkers
        });

        return true;
    }

    toggleZoneVisibility = (id: string): boolean => {
        const state = this.getState();
        const zone = state.zones.get(id);

        if(!zone) {
            return false;
        }

        const nextHidden = !zone.hidden;

        const nextZones = new Map(state.zones);
        nextZones.set(id, {
            ...zone,
            hidden: nextHidden,
        });

        const nextMarkers = new Map(state.markers);

        for (const [markerId, marker] of nextMarkers){
            if (markerId.startsWith(`geofence-${id}-piracy-`)){
                nextMarkers.set(markerId, {
                    ...marker,
                    hidden: nextHidden,
                });
            }
        }

        this.setState({
            ...state,
            zones: nextZones,
            markers: nextMarkers,
        });

        return true;
    }
    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variables 'markers'.)
    // Gets all markers.
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components
    // should use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getMarkers = (): ReadonlyMap<string, MarkerData> => {
        return this.getState().markers;
    };

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variables 'zones'.)
    // Gets all zones.
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components
    // should use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getZones = (): ReadonlyMap<string, ZoneData> => {
        return this.getState().zones;
    };

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variables 'zones'.)
    // Gets the zone with the given ID, or undefined if no such zone exists.
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components
    // should use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getZone = (id: string): Readonly<ZoneData> | undefined => {
        return this.getState().zones.get(id);
    };

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variables 'zones'.)
    // Gets all zones as a copy.
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components
    // should use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getAllZones = (): readonly Readonly<ZoneData>[] => {
        return Array.from(this.getState().zones.values());
    };

    // Sets the selected marker ID, which can be used to indicate which marker is currently selected in the UI (has a popup open).
    setSelectedMarkerId = (markerId?: string) => {
        this.updateState(state => ({ ...state, selectedMarkerId: markerId }));
    }

    // Sets the name of the marker with the given ID. Returns false if no such marker exists or if the name is invalid (e.g. blank).
    setMarkerName = (markerId: string, name: string): boolean => {
        if (!name) return false;
        const marker = this.getState().markers.get(markerId);
        if(!marker) return false;
        this.updateState(state => ({ ...state, markers: new Map(state.markers).set(markerId, { ...marker, name: name }) }));
        return true;
    }

    setMarkerPiracyIncidents = (
        markerId: string,
        incidents: any[]
    ): boolean => {
        const marker = this.getState().markers.get(markerId);

        if (!marker) {
            return false;
        }

        this.updateState(state => ({
            ...state,
            markers: new Map(state.markers).set(markerId, {
                ...marker,
                piracyIncidents: incidents,
            }),
        }));

        return true;
    };

    // Adds a line with the given data. Returns false if any of the marker IDs in the line data do not exist or if there are fewer than 2 marker IDs.
    addLineData = (lineData: LineData): boolean => {
        const state = this.getState();
        const existingLine = state.lines.get(lineData.id);
        const routeId = this.getLineRouteId(lineData, state.markers);
        if (!routeId) {
            return false;
        }

        const nextLineData: LineData = {
            ...lineData,
            // AI fix: Preserve existing hidden state when refreshing line geometry. If this
            // is a new line, derive visibility from the active route filter.
            hidden: lineData.hidden ?? existingLine?.hidden ?? this.isHiddenForVisibleRoute(routeId),
        };

        // Idempotent update: if nothing changed, skip state churn.
        if (
            existingLine &&
            existingLine.hidden === nextLineData.hidden &&
            this.areMarkerIdsEqual(existingLine.markerIds, nextLineData.markerIds)
        ) {
            return true;
        }

        // Any line touching a removed marker is removed as part of route cleanup.
        const nextLines = new Map(state.lines);
        nextLines.set(nextLineData.id, nextLineData);
        this.setState({ ...state, lines: nextLines });
        return true;
    };

    // Removes the line with the given ID. Returns false if no such line exists.
    removeLine = (lineId: string): boolean => {
        const state = this.getState();
        if (!state.lines.has(lineId)) {
            return false;
        }

        // Any line touching a removed marker is removed as part of route cleanup.
        const nextLines = new Map(state.lines);
        nextLines.delete(lineId);
        this.setState({ ...state, lines: nextLines });
        return true;
    };

    // Connects the markers with the given IDs with a line. Returns false if any of the marker IDs do not exist or if there are fewer than 2 marker IDs.
    connectMarkers = (markerIds: readonly string[], lineId?: string): boolean => {
        const lineData: LineData = { id: lineId ?? crypto.randomUUID(), markerIds: [...markerIds] };
        return this.addLineData(lineData);
    };

    // Clears all lines. Returns true on success.
    clearLines = (): boolean => {
        const state = this.getState();
        this.setState({ ...state, lines: EMPTY_LINES });
        return true;
    };

    // Applies route isolation by toggling 'hidden' flags rather than deleting entities.
    // If routeId is "default", only free markers (ownerRouteId === "default") remain visible.
    // If routeId is undefined, all markers and lines are made visible.
    isolateRoute = (routeId?: "default" | string): boolean => {
        const state = this.getState();
        const markers = new Map(state.markers);
        const lines = new Map(state.lines);

        if(!routeId) {
            // Show all markers.
            for(const [, marker] of markers) {
                if(marker.hidden) {
                    markers.set(marker.id, { ...marker, hidden: false });
                }
            }
        }
        else {
            // Show all markers associated with the route ID, and hide all others.
            for(const [, marker] of markers) {
                if(marker.ownerRouteId === routeId) {
                    if(marker.hidden) {
                        markers.set(marker.id, { ...marker, hidden: false });
                    }
                }
                else {
                    if(!marker.hidden) {
                        markers.set(marker.id, { ...marker, hidden: true });
                    }
                }
            }
        }

        // Apply the same route visibility filter to lines.
        for (const [, line] of lines) {
            const lineRouteId = this.getLineRouteId(line, markers);
            const nextHidden = routeId ? lineRouteId !== routeId : false;
            if (line.hidden !== nextHidden) {
                lines.set(line.id, { ...line, hidden: nextHidden });
            }
        }

        this.updateState(state => ({ ...state, markers, lines }));
        return true;
    }

    // Sets the 'go to' request, which causes the map to pan and zoom to the requested location.
    goTo = (request: GoToRequest) => {
        this.updateState(state => ({ ...state, goToRequest: request }));
    }

    // Pans such that a group of features (markers, zones, or lines) are in view.
    goToFeatureGroup = (featureIds: readonly string[]) => {
        if(featureIds.length === 0) return;
        // Map view consumes this request and fits the camera to all feature extents.
        this.updateState(state => ({ ...state, goToFeatureGroupRequest: { featureIds } }));
    }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variable 'lines'.)
    // Gets all lines.
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components
    // should use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getLines = (): ReadonlyMap<string, LineData> => {
        return this.getState().lines;
    };

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variable 'lines'.)
    // Gets the line with the given ID, or undefined if no such line exists.
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components
    // should use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getLine = (id: string): Readonly<LineData> | undefined => {
        return this.getState().lines.get(id);
    };

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variable 'lines'.)
    // Gets all lines as a copy.
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components
    // should use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getAllLines = (): readonly Readonly<LineData>[] => {
        return Array.from(this.getState().lines.values());
    };

    // Initializer for the MapDataStore. Call during app startup.
    static initialize() {
        super.initialize(new MapDataStore());
    }
}

declare global {
    interface IAppState {
        readonly MapData: MapDataStore;
    }
}
