import { UnsubscribeFunction } from "../Helpers";
import { DataStoreBase, StateInterfaceBase } from "../App/DataStore";
import type { LineData, MapDataContextType, MarkerData, ZoneData } from "../App/types";

export interface MapDataState extends StateInterfaceBase {
    markers: ReadonlyMap<string, MarkerData>;
    zones: ReadonlyMap<string, ZoneData>;
    lines: ReadonlyMap<string, LineData>;
}

const EMPTY_MARKERS: ReadonlyMap<string, MarkerData> = new Map();
const EMPTY_ZONES: ReadonlyMap<string, ZoneData> = new Map();
const EMPTY_LINES: ReadonlyMap<string, LineData> = new Map();

export class MapDataStore extends DataStoreBase<MapDataState> implements MapDataContextType {
    private _impl: MapDataContextType | null = null;

    private constructor() {
        super({ name: "MapData", markers: EMPTY_MARKERS, zones: EMPTY_ZONES, lines: EMPTY_LINES });
    }

    registerImplementation = (impl: MapDataContextType): UnsubscribeFunction => {
        this._impl = impl;
        this.syncSnapshot(impl.markers, impl.zones, impl.lines);
        return () => {
            if (this._impl === impl) {
                this._impl = null;
                this.syncSnapshot(EMPTY_MARKERS, EMPTY_ZONES, EMPTY_LINES);
            }
        };
    };

    syncSnapshot = (
        markers: ReadonlyMap<string, MarkerData>,
        zones: ReadonlyMap<string, ZoneData>,
        lines: ReadonlyMap<string, LineData>
    ) => {
        const state = this.getState();
        if (state.markers === markers && state.zones === zones && state.lines === lines) {
            return;
        }
        this.setState({ ...state, markers, zones, lines });
    };

    get markers(): ReadonlyMap<string, MarkerData> {
        return this._impl?.markers ?? this.getState().markers;
    }

    addMarker = (lat: number, lon: number, mgrsText?: string): boolean => {
        return this._impl?.addMarker(lat, lon, mgrsText) ?? false;
    };

    removeMarker = (id: string): boolean => {
        return this._impl?.removeMarker(id) ?? false;
    };

    getMarker = (id: string): Readonly<MarkerData> | undefined => {
        return this._impl?.getMarker(id) ?? this.getState().markers.get(id);
    };

    getAllMarkers = (): readonly Readonly<MarkerData>[] => {
        return this._impl?.getAllMarkers() ?? Array.from(this.getState().markers.values());
    };

    clearMarkers = (): boolean => {
        return this._impl?.clearMarkers() ?? false;
    };

    get zones(): ReadonlyMap<string, ZoneData> {
        return this._impl?.zones ?? this.getState().zones;
    }

    getZone = (id: string): Readonly<ZoneData> | undefined => {
        return this._impl?.getZone(id) ?? this.getState().zones.get(id);
    };

    getAllZones = (): readonly Readonly<ZoneData>[] => {
        return this._impl?.getAllZones() ?? Array.from(this.getState().zones.values());
    };

    get lines(): ReadonlyMap<string, LineData> {
        return this._impl?.lines ?? this.getState().lines;
    }

    connectMarkers = (markerIds: readonly string[]): boolean => {
        return this._impl?.connectMarkers(markerIds) ?? false;
    };

    clearLines = (): boolean => {
        return this._impl?.clearLines() ?? false;
    };

    getLine = (id: string): Readonly<LineData> | undefined => {
        return this._impl?.getLine(id) ?? this.getState().lines.get(id);
    };

    getAllLines = (): readonly Readonly<LineData>[] => {
        return this._impl?.getAllLines() ?? Array.from(this.getState().lines.values());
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
