import { useEffect } from "react";
import type { MutableRefObject, RefObject } from "react";

import Feature from "ol/Feature";
import LineString from "ol/geom/LineString";
import Point from "ol/geom/Point";
import Polygon from "ol/geom/Polygon";
import VectorSource from "ol/source/Vector";
import Overlay from "ol/Overlay";
import { fromLonLat } from "ol/proj";

import type { LineFeature, LonLat, MapEvent, MarkerFeature, ZoneFeature } from "../types";
import type { LineData, MarkerData, ZoneData } from "../../types";
import { lineStyle, markerStyle, selectedMarkerStyle, polygonRiskStyle } from "../utils/openLayersHelpers";

// These hooks reconcile store state to OpenLayers VectorSource content.
// Think of them as "diff and apply" layers for map features.
interface MarkerSyncParams {
    markers: ReadonlyMap<string, MarkerData>;
    source: VectorSource;
    popupMarkerId: string | null | undefined;
    closeMarkerPopup: () => void;
    zonePopupOverlayRef: RefObject<Overlay | null>;
    onMapEventRef: MutableRefObject<((event: MapEvent) => void) | undefined>;
}

export function useMarkerFeatureSync(params: MarkerSyncParams): void {
    const { markers, source, popupMarkerId, closeMarkerPopup, zonePopupOverlayRef, onMapEventRef } = params;

    useEffect(() => {
        // Phase 1: prune features that no longer exist in store state.
        for (const feature of Array.from(source.getFeatures())) {
            const featureId = feature.getId();
            if (typeof featureId === "string" && !markers.has(featureId)) {
                source.removeFeature(feature);
                zonePopupOverlayRef.current?.setPosition(undefined);
                if (popupMarkerId === featureId) {
                    closeMarkerPopup();
                }

                // No reliable coordinate is available during prune, so this event carries
                // only the removed marker id for consumers that need cleanup behavior.
                onMapEventRef.current?.({
                    type: "markerRemoved",
                    markerId: featureId,
                    coordinates: [0, 0],
                });
            }
        }

        // Phase 2: upsert current store markers into OL source.
        for (const [markerId, markerData] of markers.entries()) {
            const existingFeature = source.getFeatureById(markerId);
            if (existingFeature) {
                existingFeature.setStyle(
                    markerData.hidden
                        ? []
                        : popupMarkerId === markerId
                            ? selectedMarkerStyle()
                            : markerStyle()
                );

                continue;
            }

            const lonLat: LonLat = [markerData.lon, markerData.lat];
            const marker = new Feature({ geometry: new Point(fromLonLat(lonLat)) });
            const markerProps: MarkerFeature = {
                id: markerId,
                type: "marker",
                name: markerData.name || "Marker",
                lonLat,
                mgrs: markerData.mgrs,
            };

            marker.setId(markerId);
            marker.setProperties(markerProps);
            marker.setStyle(markerData.hidden ? [] : popupMarkerId === markerId ? selectedMarkerStyle() : markerStyle());
            source.addFeature(marker);
        }
    }, [markers, source, popupMarkerId, closeMarkerPopup, zonePopupOverlayRef, onMapEventRef]);
}

interface LineSyncParams {
    lines: ReadonlyMap<string, LineData>;
    markers: ReadonlyMap<string, MarkerData>;
    source: VectorSource;
}

export function useLineFeatureSync(params: LineSyncParams): void {
    const { lines, markers, source } = params;

    useEffect(() => {
        // Phase 1: prune features that no longer exist in store state.
        for (const feature of Array.from(source.getFeatures())) {
            const featureId = feature.getId();
            if (typeof featureId === "string" && !lines.has(featureId)) {
                source.removeFeature(feature);
            }
        }

        // Phase 2: rebuild or update line geometry from the current marker set.
        for (const [lineId, line] of lines.entries()) {
            const coordinates: LonLat[] = [];
            let missingMarker = false;

            for (const markerId of line.markerIds) {
                const marker = markers.get(markerId);
                if (!marker) {
                    missingMarker = true;
                    break;
                }
                coordinates.push([marker.lon, marker.lat]);
            }

            if (missingMarker || coordinates.length < 2) {
                continue;
            }

            const lineProps: LineFeature = { id: lineId, type: "line", markerIds: [...line.markerIds] };
            const existingFeature = source.getFeatureById(lineId);
            if (existingFeature) {
                // Existing line IDs are stable, but geometry must be refreshed when
                // marker order/contents change.
                existingFeature.setGeometry(new LineString(coordinates.map((coord) => fromLonLat(coord))));
                existingFeature.setProperties(lineProps);
                existingFeature.setStyle(
                    line.hidden
                        ? []
                        : lineStyle()
                );
                continue;
            }

            const lineFeature = new Feature({ geometry: new LineString(coordinates.map((coord) => fromLonLat(coord))) });
            lineFeature.setId(lineId);
            lineFeature.setProperties(lineProps);
            lineFeature.setStyle(line.hidden ? [] : lineStyle());
            source.addFeature(lineFeature);
        }
    }, [lines, markers, source]);
}

export function useZoneFeaturePrune(zones: ReadonlyMap<string, ZoneData>, source: VectorSource): void {
    useEffect(() => {
        // Phase 1: prune features that no longer exist in store state.
        for (const feature of Array.from(source.getFeatures())) {
            const featureId = feature.getId();
            if (typeof featureId === "string" && !zones.has(featureId)) {
                source.removeFeature(feature);
            }
        }

        for (const [zoneId, zone] of zones.entries()) {
            const existingFeature = source.getFeatureById(zoneId);

            if (existingFeature) {
                existingFeature.setProperties({
                    id: zone.id,
                    type: "zone",
                    name: zone.name,
                    riskScore: zone.riskScore,
                    reason: zone.reason,
                    owner: zone.owner,
                    coordinates: zone.coordinates
                });
                existingFeature.setStyle(
                    zone.hidden
                        ? []
                        : polygonRiskStyle(zone.name, zone.riskScore)
                );

                continue;
            }

            const feature = new Feature(
                new Polygon([
                    zone.coordinates.map((coord) => fromLonLat(coord))
                ])
            );

            const zoneProps: ZoneFeature = {
                id: zone.id,
                type: "zone",
                name: zone.name,
                riskScore: zone.riskScore,
                reason: zone.reason,
                owner: zone.owner,
                coordinates: zone.coordinates,
            };

            feature.setId(zoneId);
            feature.setProperties(zoneProps);

            feature.setStyle(
                zone.hidden
                    ? []
                    : polygonRiskStyle(zone.name, zone.riskScore)
            );

            source.addFeature(feature);
        }
    }, [zones, source]);
}
