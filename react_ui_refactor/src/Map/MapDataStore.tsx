import { DataStoreBase, StateInterfaceBase } from "../App/DataStore";
import type { LineData, MarkerData, ZoneData } from "../App/types";

export interface MapDataState extends StateInterfaceBase {
    markers: ReadonlyMap<string, MarkerData>;
    zones: ReadonlyMap<string, ZoneData>;
    lines: ReadonlyMap<string, LineData>;
}

const EMPTY_MARKERS: ReadonlyMap<string, MarkerData> = new Map();
const EMPTY_ZONES: ReadonlyMap<string, ZoneData> = new Map();
const EMPTY_LINES: ReadonlyMap<string, LineData> = new Map();

export class MapDataStore extends DataStoreBase<MapDataState> {
    private constructor() {
        super({ name: "MapData", markers: EMPTY_MARKERS, zones: EMPTY_ZONES, lines: EMPTY_LINES });
    }

    // Internal helper used by map implementation when it already has the full marker payload.
    addMarkerData = (markerData: MarkerData): boolean => {
        const state = this.getState();
        const nextMarkers = new globalThis.Map(state.markers);
        nextMarkers.set(markerData.id, markerData);
        this.setState({ ...state, markers: nextMarkers });
        return true;
    };

    addMarker = (lat: number, lon: number, mgrsText?: string): boolean => {
        const markerData: MarkerData = {
            id: crypto.randomUUID(),
            lat,
            lon,
            mgrs: mgrsText ?? "",
            timestamp: Date.now(),
        };
        return this.addMarkerData(markerData);
    };

    removeMarker = (id: string): boolean => {
        const state = this.getState();
        if (!state.markers.has(id)) {
            return false;
        }

        const nextMarkers = new globalThis.Map(state.markers);
        nextMarkers.delete(id);

        const nextLines = new globalThis.Map(state.lines);
        for (const [lineId, line] of state.lines.entries()) {
            if (line.markerIds.includes(id)) {
                nextLines.delete(lineId);
            }
        }

        this.setState({ ...state, markers: nextMarkers, lines: nextLines });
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
        this.setState({ ...state, markers: EMPTY_MARKERS, lines: EMPTY_LINES });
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

        const nextLines = new globalThis.Map(state.lines);
        nextLines.set(lineData.id, lineData);
        this.setState({ ...state, lines: nextLines });
        return true;
    };

    removeLine = (lineId: string): boolean => {
        const state = this.getState();
        if (!state.lines.has(lineId)) {
            return false;
        }

        const nextLines = new globalThis.Map(state.lines);
        nextLines.delete(lineId);
        this.setState({ ...state, lines: nextLines });
        return true;
    };

    connectMarkers = (markerIds: readonly string[]): boolean => {
        const lineData: LineData = { id: crypto.randomUUID(), markerIds: [...markerIds] };
        return this.addLineData(lineData);
    };

    clearLines = (): boolean => {
        const state = this.getState();
        this.setState({ ...state, lines: EMPTY_LINES });
        return true;
    };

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



