/**
 * MapView
 *
 * Thin wrapper that hosts the OpenLayers map and translates map events into
 * higher-level callbacks expected by the surrounding React UI.
 */

import React, { useCallback } from "react";
import OpenLayersTest from "./OpenLayersTest";
import type { OLInfo, GoToRequest, MapEvent } from "./types";
import { useMapData } from "./MapDataContext";

// Props are mostly pass-through toggles/handlers for the underlying OpenLayers component.
export interface MapViewProps {
    // Layer visibility
    showZones?: boolean;
    showMarkers?: boolean;
    showHeatIncidents?: boolean;

    // Control tokens
    requestClearMarkers?: number;
    goToRequest?: GoToRequest;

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
        goToRequest,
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

    // Access centralized data store.
    //
    // We only need `getMarker()` here so we can enrich certain events (like markerAdded)
    // with the full marker payload for convenience.
    const { getMarker } = useMapData();

    // Handle map events and notify parent
    const handleMapEvent = useCallback((event: MapEvent) => {
        // Notify generic event handler
        onMapEvent?.(event);

        // Notify specific handlers.
        // Keeping these separate makes it easy for consumers to subscribe to either
        // the generic stream (`onMapEvent`) or specific events.
        switch (event.type) {
            case "markerAdded": {
                // Small delay: the OpenLayers component may emit the event before React state
                // finishes updating; waiting a tick ensures `getMarker()` sees the new marker.
                setTimeout(() => {
                    const marker = getMarker(event.markerId);
                    if (marker) {
                        onMarkerAdded?.(marker);
                    }
                }, 50);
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
    }, [getMarker, onMarkerAdded, onMarkerRemoved, onZoneClicked, onMapEvent]);

    return (
        <div className={className} style={style || { width: "100%", height: "100%" }}>
            <OpenLayersTest
                showZones={showZones}
                showMarkers={showMarkers}
                showHeatIncidents={showHeatIncidents}
                requestClearMarkers={requestClearMarkers}
                goToRequest={goToRequest}
                onInfo={onInfo}
                onLastClick={onLastClick}
                onMarkersCount={onMarkersCount}
                onMapEvent={handleMapEvent}
            />
        </div>
    );
}
