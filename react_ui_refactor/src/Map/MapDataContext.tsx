import type { MarkerData, ZoneData } from "../App/types";
import { useDataStoreValue } from "../App/DataStore";
import type { MapDataState } from "./MapDataStore";

export type { MarkerData, ZoneData };

export function useMapData<DataType>(selector: (state: MapDataState) => DataType): DataType {
    return useDataStoreValue("MapData", selector);
}
