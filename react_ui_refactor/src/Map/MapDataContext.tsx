import type { MapDataContextType, MarkerData, ZoneData } from "../App/types";

export type { MapDataContextType, MarkerData, ZoneData };

export function useMapData(): MapDataContextType {
    return AppState.MapData;
}
