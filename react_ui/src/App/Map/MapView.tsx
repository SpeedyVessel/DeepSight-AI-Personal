/**
 * MapView
 *
 * Thin wrapper that hosts the OpenLayers map and translates map events into
 * higher-level callbacks expected by the surrounding React UI.
 */

import React, { useCallback } from "react";
import OpenLayersTest from "./OpenLayersTest";
import { useMapData } from "./MapDataStore";
import type { OLInfo, MapEvent, SeedHeatPoint } from "./types";

// Props are mostly pass-through toggles/handlers for the underlying OpenLayers component.
export interface MapViewProps {
    // Layer visibility
    showZones?: boolean;
    showMarkers?: boolean;
    showHeatIncidents?: boolean;
    // Initial heat points to seed the heatmap layer
    seedHeatPoints?: SeedHeatPoint[];

    // Control tokens
    requestClearMarkers?: number;

    // Event callbacks
    onInfo?: (info: OLInfo) => void;
    onLastClick?: (latLon: [number, number] | null) => void;
    onMarkersCount?: (count: number) => void;
    onMapEvent?: (event: MapEvent) => void;

    // Specific event handlers
    onMarkerAdded?: (marker: { id: string; lat: number; lon: number; mgrs: string }) => void;
    onMarkerRemoved?: (markerId: string) => void;
    onZoneClicked?: (zoneId: string) => void;

    // Styling
    className?: string;
    style?: React.CSSProperties;
}

export default function MapView(props: MapViewProps) {
    const {
        showZones = true,
        showMarkers = true,
        showHeatIncidents = true,
        requestClearMarkers,
        // Initial heat points to seed the heatmap layer
        seedHeatPoints,
        onInfo,
        onLastClick,
        onMarkersCount,
        onMapEvent,
        onMarkerAdded,
        onMarkerRemoved,
        onZoneClicked,
        className,
        style,
    } = props;

    const markers = useMapData((state) => state.markers);

    // Translate low-level map events into optional consumer callbacks.
    const handleMapEvent = useCallback((event: MapEvent) => {
        // Notify generic event handler
        onMapEvent?.(event);

        // Notify specific handlers.
        switch (event.type) {
            case "markerAdded": {
                const marker = markers.get(event.markerId);
                if (marker) {
                    onMarkerAdded?.(marker);
                }
                break;
            }
            case "markerRemoved": {
                onMarkerRemoved?.(event.markerId);
                break;
            }
            case "zoneClicked": {
                onZoneClicked?.(event.zoneId);
                break;
            }
        }
    }, [markers, onMarkerAdded, onMarkerRemoved, onZoneClicked, onMapEvent]);

    return (
        <div className={className} style={style || { width: "100%", height: "100%" }}>
            <OpenLayersTest
                showZones={showZones}
                showMarkers={showMarkers}
                showHeatIncidents={showHeatIncidents}
                //pass seedHeatPoints to OpenLayersTest to initialize the heatmap layer
                seedHeatPoints={seedHeatPoints}
                requestClearMarkers={requestClearMarkers}
                onInfo={onInfo}
                onLastClick={onLastClick}
                onMarkersCount={onMarkersCount}
                onMapEvent={handleMapEvent}
            />
        </div>
    );
}

