import { DataStoreBase, StateInterfaceBase } from "../App/DataStore";
import type { LineData, MarkerData, ZoneData } from "../App/types";
import * as mgrs from "mgrs";
import { GoToRequest } from "./types";

export interface MapDataState extends StateInterfaceBase {
    markers: ReadonlyMap<string, MarkerData>;
    zones: ReadonlyMap<string, ZoneData>;
    lines: ReadonlyMap<string, LineData>;
    selectedMarkerId?: string;
    goToRequest?: GoToRequest;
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

const EMPTY_MARKERS: ReadonlyMap<string, MarkerData> = new Map(); // potential optimization: multimap or Map<routeId, MarkerData[]> if we lookup by routeId more often than markerId
const EMPTY_ZONES: ReadonlyMap<string, ZoneData> = new Map();
const EMPTY_LINES: ReadonlyMap<string, LineData> = new Map();

export class MapDataStore extends DataStoreBase<MapDataState, MapDataEventMap> {
    private constructor() {
        super({ name: "MapData", markers: EMPTY_MARKERS, zones: EMPTY_ZONES, lines: EMPTY_LINES });
    }

    private addMarkerData = (markerData: MarkerData): boolean => {
        const state = this.getState();
        const nextMarkers = new Map(state.markers);
        nextMarkers.set(markerData.id, markerData);
        this.setState({ ...state, markers: nextMarkers });
        this.emitEvent({ type: "markerAdded", marker: markerData });
        return true;
    };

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

    removeMarker = (id: string): boolean => {
        const state = this.getState();
        const marker = state.markers.get(id);
        if (!marker) {
            return false;
        }

        const nextMarkers = new Map(state.markers);
        nextMarkers.delete(id);

        const nextLines = new Map(state.lines);
        for (const [lineId, line] of state.lines.entries()) {
            if (line.markerIds.includes(id)) {
                nextLines.delete(lineId);
            }
        }

        // AI-detected bugfix: update selectedMarkerId if the selected marker is removed
        this.setState({ ...state, markers: nextMarkers, lines: nextLines, selectedMarkerId: state.selectedMarkerId === id ? undefined : state.selectedMarkerId });
        this.emitEvent({ type: "markerRemoved", marker });
        return true;
    };

    getMarker = (id: string): Readonly<MarkerData> | undefined => {
        return this.getState().markers.get(id);
    };

    getAllMarkers = (): readonly Readonly<MarkerData>[] => {
        return Array.from(this.getState().markers.values());
    };

    clearMarkers = (): boolean => {
        const state = this.getState();
        const markerIds = Array.from(state.markers.keys());
        // AI-detected bugfix: update selectedMarkerId if the selected marker is removed
        this.setState({ ...state, markers: EMPTY_MARKERS, lines: EMPTY_LINES, selectedMarkerId: undefined });
        this.emitEvent({ type: "markersCleared", markerIds });
        return true;
    };

    setZones = (zones: ReadonlyMap<string, ZoneData>) => {
        const state = this.getState();
        if (state.zones === zones) {
            return;
        }
        this.setState({ ...state, zones });
    };

    getMarkers = (): ReadonlyMap<string, MarkerData> => {
        return this.getState().markers;
    };

    getZones = (): ReadonlyMap<string, ZoneData> => {
        return this.getState().zones;
    };

    getZone = (id: string): Readonly<ZoneData> | undefined => {
        return this.getState().zones.get(id);
    };

    getAllZones = (): readonly Readonly<ZoneData>[] => {
        return Array.from(this.getState().zones.values());
    };

    setSelectedMarkerId = (markerId?: string) => {
        this.updateState(state => ({ ...state, selectedMarkerId: markerId }));
    }

    setMarkerName = (markerId: string, name: string): boolean => {
        if(!name) return false;
        this.updateState(state => ({...state, markers: new Map(state.markers).set(markerId, {...state.markers.get(markerId)!, name: name})}));
        return true;
    }

    addLineData = (lineData: LineData): boolean => {
        const state = this.getState();

        if (lineData.markerIds.length < 2) {
            return false;
        }

        for (const markerId of lineData.markerIds) {
            if (!state.markers.has(markerId)) {
                return false;
            }
        }

        const nextLines = new Map(state.lines);
        nextLines.set(lineData.id, lineData);
        this.setState({ ...state, lines: nextLines });
        return true;
    };

    removeLine = (lineId: string): boolean => {
        const state = this.getState();
        if (!state.lines.has(lineId)) {
            return false;
        }

        const nextLines = new Map(state.lines);
        nextLines.delete(lineId);
        this.setState({ ...state, lines: nextLines });
        return true;
    };

    connectMarkers = (markerIds: readonly string[], lineId?: string): boolean => {
        const lineData: LineData = { id: lineId ?? crypto.randomUUID(), markerIds: [...markerIds] };
        return this.addLineData(lineData);
    };

    clearLines = (): boolean => {
        const state = this.getState();
        this.setState({ ...state, lines: EMPTY_LINES });
        return true;
    };

    goTo = (request: GoToRequest) => {
        this.updateState(state => ({ ...state, goToRequest: request }));
    }

    getLines = (): ReadonlyMap<string, LineData> => {
        return this.getState().lines;
    };

    getLine = (id: string): Readonly<LineData> | undefined => {
        return this.getState().lines.get(id);
    };

    getAllLines = (): readonly Readonly<LineData>[] => {
        return Array.from(this.getState().lines.values());
    };

    static initialize() {
        super.initialize(new MapDataStore());
    }
}

declare global {
    interface IAppState {
        readonly MapData: MapDataStore;
    }
}
