/**
 * OpenLayersTest
 *
 * This component owns the OpenLayers map instance and wires it up to React.
 * Map marker/zone state is owned here and registered into AppState.MapData.
 *
 * Important: OpenLayers generally uses [lon, lat] coordinate order.
 */

import React, { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import * as mgrs from "mgrs";

import OLMap from "ol/Map.js";
import View from "ol/View.js";
import TileLayer from "ol/layer/Tile.js";
import VectorLayer from "ol/layer/Vector.js";
import HeatmapLayer from "ol/layer/Heatmap.js";
import XYZ from "ol/source/XYZ.js";
import VectorSource from "ol/source/Vector.js";
import Feature from "ol/Feature.js";
import Point from "ol/geom/Point.js";
import LineString from "ol/geom/LineString.js";
import Polygon from "ol/geom/Polygon.js";
import Overlay from "ol/Overlay.js";
import { fromLonLat, toLonLat } from "ol/proj.js";
import Style from "ol/style/Style.js";
import Icon from "ol/style/Icon.js";
import Stroke from "ol/style/Stroke.js";
import Fill from "ol/style/Fill.js";
import Text from "ol/style/Text.js";
import type MapBrowserEvent from "ol/MapBrowserEvent.js";

// OpenLayers types are defined separately so both the map and UI can share them.
// Import types from separate file
import type {
    FeatureProperties,
    LineFeature,
    MarkerFeature,
    ZoneFeature,
    HeatFeature,
    MapEvent,
    OpenLayersTestProps,
    LonLat,
    LatLon,
} from "./types";
import { isMarkerFeature, isZoneFeature } from "./types";

// App event access (MapData is registered through AppState.MapDataStore)
import { useAppContext } from "../App/AppContext";
import { useDataStoreValue } from "../App/DataStore";
import type { LineData, MarkerData, ZoneData } from "../App/types";
import MarkerPopup from "./components/MarkerPopup";
import type { SidebarResponse } from "../API/API";

//  Map / UI constants 
// Keep these together so it is easy to tweak defaults without hunting through the file.
// Constants
const TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const DEFAULT_CENTER: LonLat = [-84.39, 33.75];
const DEFAULT_ZOOM = 12;
const ANIMATION_DURATION = 650;

const HEATMAP_CONFIG = {
    blur: 26,
    radius: 16,
} as const;

const RISK_COLORS = {
    high: { threshold: 80, fill: "rgba(255, 59, 48, 0.06)", stroke: "rgba(255, 59, 48, 1)" },
    medium: { threshold: 60, fill: "rgba(255, 149, 0, 0.05)", stroke: "rgba(255, 149, 0, 1)" },
    low: { threshold: 40, fill: "rgba(255, 204, 0, 0.04)", stroke: "rgba(255, 204, 0, 1)" },
    minimal: { threshold: 0, fill: "rgba(52, 199, 89, 0.035)", stroke: "rgba(52, 199, 89, 1)" },
} as const;

const POPUP_STYLE = {
    background: "rgba(30,30,30,0.95)",
    color: "#fff",
    border: "1px solid rgba(255,255,255,0.12)",
    borderRadius: "10px",
    padding: "10px 12px",
    fontFamily: "system-ui, sans-serif",
    fontSize: "13px",
    minWidth: "220px",
    boxShadow: "0 8px 24px rgba(0,0,0,0.4)",
    pointerEvents: "auto",
} as const;

const PIN_SVG = `
<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 24 24">
  <path fill="#ff3b30" d="M12 2c-3.314 0-6 2.686-6 6c0 4.5 6 14 6 14s6-9.5 6-14c0-3.314-2.686-6-6-6z"/>
  <circle cx="12" cy="8" r="2.3" fill="#ffffff"/>
</svg>
`;

//  Small helpers 
// These are intentionally plain functions (no hooks) so they can be reused anywhere.
// Utility Functions
function svgDataUri(svg: string): string {
    return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg.trim())}`;
}

function generateId(): string {
    return crypto.randomUUID();
}

//  Styling helpers 
// OpenLayers styles are objects; creating them via functions keeps the OL wiring cleaner.
// Styling Functions
function markerStyle(): Style {
    return new Style({
        image: new Icon({
            src: svgDataUri(PIN_SVG),
            anchor: [0.5, 1],
            scale: 1,
        }),
    });
}

function lineStyle(): Style {
    return new Style({
        stroke: new Stroke({
            color: "rgba(30, 144, 255, 0.9)",
            width: 3,
        }),
    });
}

function getRiskColor(score: number, type: "fill" | "stroke"): string {
    if (score >= RISK_COLORS.high.threshold) return RISK_COLORS.high[type];
    if (score >= RISK_COLORS.medium.threshold) return RISK_COLORS.medium[type];
    if (score >= RISK_COLORS.low.threshold) return RISK_COLORS.low[type];
    return RISK_COLORS.minimal[type];
}

function polygonRiskStyle(name: string, score: number): Style {
    return new Style({
        stroke: new Stroke({ width: 2, color: getRiskColor(score, "stroke") }),
        fill: new Fill({ color: getRiskColor(score, "fill") }),
        text: new Text({
            text: `${name}\nRisk ${score}`,
            font: "bold 12px system-ui, sans-serif",
            fill: new Fill({ color: "rgba(0,0,0,0.9)" }),
            stroke: new Stroke({ color: "rgba(255,255,255,0.95)", width: 3 }),
            offsetY: -6,
        }),
    });
}

function makeHeatPoint(id: string, lon: number, lat: number, weight: number, name?: string): Feature {
    const feature = new Feature({
        geometry: new Point(fromLonLat([lon, lat])),
    });
    feature.setId(id);
    feature.set("weight", weight);

    const props: HeatFeature = {
        id,
        type: "heat",
        name: name ?? "Incident",
        weight,
        lonLat: [lon, lat],
    };
    feature.setProperties(props);

    return feature;
}

// ---- Popup HTML generators ----
// We build simple HTML strings for the OL Overlay. This keeps the overlay lightweight.
// Popup HTML Generators
function createZonePopupHTML(zone: ZoneFeature): string {
    return `
    <div style="font-weight:800; margin-bottom:6px;">${zone.name}</div>
    <div style="margin-bottom:6px;">Risk Score: <b>${zone.riskScore}</b></div>
    ${zone.reason ? `<div style="margin-bottom:6px;">Reason: ${zone.reason}</div>` : ""}
    ${zone.owner ? `<div style="opacity:.85;">Owner: ${zone.owner}</div>` : ""}
  `;
}

//  React component 
// The OL map is created once in an effect; subsequent effects mostly toggle visibility / sync state.
// Main Component
export default function OpenLayersTest(props: OpenLayersTestProps) {
    const {
        showZones,
        showMarkers,
        showHeatIncidents,
        onInfo,
        onLastClick,
        onMarkersCount,
        onMapEvent,
        requestClearMarkers,
        goToRequest,
        seedZones,
        seedHeatPoints,
    } = props;

    const AppContext = useAppContext();
    const markers = useDataStoreValue("MapData", (state) => state.markers);
    const zones = useDataStoreValue("MapData", (state) => state.zones);
    const lines = useDataStoreValue("MapData", (state) => state.lines);
    //const [popupMarkerId, setPopupMarkerId] = useState<string | null>(null);
    const popupMarkerId = useDataStoreValue("MapData", (state) => state.selectedMarkerId);
    const [popupTab, setPopupTab] = useState(0);
    const [gridSectionsByMgrs, setGridSectionsByMgrs] = useState(new globalThis.Map<string, SidebarResponse>());

    const zonePopupElRef = useRef<HTMLDivElement | null>(null);
    const zonePopupOverlayRef = useRef<Overlay | null>(null);
    const markerPopupHostRef = useRef<HTMLDivElement | null>(null);
    const markerPopupOverlayRef = useRef<Overlay | null>(null);

    const markersRef = useRef(markers);
    const zonesRef = useRef(zones);
    const linesRef = useRef(lines);
    const popupMarkerIdRef = useRef<string | null>(popupMarkerId || null);
    const onInfoRef = useRef(onInfo);
    const onLastClickRef = useRef(onLastClick);
    const onMapEventRef = useRef(onMapEvent);
    const gridSectionsByMgrsRef = useRef(gridSectionsByMgrs);
    const gridSectionInFlightRef = useRef(new Set<string>());

    markersRef.current = markers;
    zonesRef.current = zones;
    linesRef.current = lines;
    popupMarkerIdRef.current = popupMarkerId || null;
    onInfoRef.current = onInfo;
    onLastClickRef.current = onLastClick;
    onMapEventRef.current = onMapEvent;
    gridSectionsByMgrsRef.current = gridSectionsByMgrs;

    const addMarkerData = useCallback((markerData: MarkerData, emitEvent: boolean) => {
        const markerAdded = AppState.MapData.addMarker(markerData.lat, markerData.lon, markerData.ownerRouteId, markerData.name, markerData.mgrs, markerData.id, markerData.timestamp);
        if (!markerAdded) {
            return false;
        }
        if (emitEvent) {
            AppContext.emit({
                type: "markerAdded",
                markerId: markerData.id,
                coordinates: [markerData.lat, markerData.lon],
            });
        }
        return true;
    }, [AppContext]);

    const addMarker = useCallback((lat: number, lon: number, mgrsText?: string) => {
        const markerMgrs = mgrsText ?? (mgrs.forward([lon, lat], 5) as string);
        const markerData: MarkerData = {
            id: generateId(),
            lat,
            lon,
            mgrs: markerMgrs,
            timestamp: Date.now(),
            ownerRouteId: AppState.Navigation.getActiveRouteId(),
        };
        return addMarkerData(markerData, true);
    }, [addMarkerData]);

    const removeLineById = useCallback((lineId: string, emitEvent: boolean) => {
        const existing = linesRef.current.get(lineId);
        if (!existing) {
            return false;
        }

        const removed = AppState.MapData.removeLine(lineId);
        if (!removed) {
            return false;
        }

        const lineFeature = linesSourceRef.current.getFeatureById(lineId);
        if (lineFeature) {
            linesSourceRef.current.removeFeature(lineFeature);
        }

        if (emitEvent) {
            AppContext.emit({ type: "lineRemoved", lineId });
        }
        return true;
    }, [AppContext]);

    const removeMarker = useCallback((id: string) => {
        const marker = markersRef.current.get(id);
        if (!marker) {
            return false;
        }

        const lineIdsToRemove = Array.from(linesRef.current.values())
            .filter((line) => line.markerIds.includes(id))
            .map((line) => line.id);

        const removed = AppState.MapData.removeMarker(id);
        if (!removed) {
            return false;
        }

        AppContext.emit({
            type: "markerRemoved",
            markerId: id,
            coordinates: [marker.lat, marker.lon],
        });
        lineIdsToRemove.forEach((lineId) => AppContext.emit({ type: "lineRemoved", lineId }));
        return true;
    }, [AppContext]);

    const getMarker = useCallback((id: string) => {
        return AppState.MapData.getMarker(id);
    }, []);

    const getAllMarkers = useCallback(() => {
        return AppState.MapData.getAllMarkers();
    }, []);

    const clearMarkers = useCallback(() => {
        const markersToClear = Array.from(markersRef.current.values());
        const lineIdsToRemove = Array.from(linesRef.current.keys());

        const cleared = AppState.MapData.clearMarkers();
        if (!cleared) {
            return false;
        }

        markersToClear.forEach((marker) => {
            AppContext.emit({
                type: "markerRemoved",
                markerId: marker.id,
                coordinates: [marker.lat, marker.lon],
            });
        });
        linesSourceRef.current.clear();
        lineIdsToRemove.forEach((lineId) => AppContext.emit({ type: "lineRemoved", lineId }));
        return true;
    }, [AppContext]);

    const getZone = useCallback((id: string) => {
        return AppState.MapData.getZone(id);
    }, []);

    const getAllZones = useCallback(() => {
        return AppState.MapData.getAllZones();
    }, []);

    const getLine = useCallback((id: string) => {
        return AppState.MapData.getLine(id);
    }, []);

    const getAllLines = useCallback(() => {
        return AppState.MapData.getAllLines();
    }, []);

    const closeMarkerPopup = useCallback(() => {
        AppState.MapData.setSelectedMarkerId(undefined);
        setPopupTab(0);
        markerPopupOverlayRef.current?.setPosition(undefined);
    }, []);

    const maybeFetchGridSection = useCallback((mgrsText?: string | null) => {
        if (!mgrsText || !global.Endpoint?.getGridSections) {
            return;
        }

        if (gridSectionsByMgrsRef.current.has(mgrsText) || gridSectionInFlightRef.current.has(mgrsText)) {
            return;
        }

        gridSectionInFlightRef.current.add(mgrsText);
        void global.Endpoint.getGridSections(mgrsText)
            .then((response) => {
                const sidebar = response as SidebarResponse;
                setGridSectionsByMgrs((prev) => {
                    const next = new globalThis.Map(prev);
                    next.set(mgrsText, sidebar);
                    return next;
                });
            })
            .catch(() => {
                // Keep popup resilient if sections fetch fails.
            })
            .finally(() => {
                gridSectionInFlightRef.current.delete(mgrsText);
            });
    }, []);

    const openMarkerPopup = useCallback((markerId: string) => {
        const marker = markersRef.current.get(markerId);
        if (!marker) {
            closeMarkerPopup();
            return;
        }

        const markerCoordinate = fromLonLat([marker.lon, marker.lat]);
        zonePopupOverlayRef.current?.setPosition(undefined);
        markerPopupOverlayRef.current?.setPosition(markerCoordinate);
        maybeFetchGridSection(marker.mgrs);
        AppState.MapData.setSelectedMarkerId(markerId);
        setPopupTab(0);
    }, [closeMarkerPopup, maybeFetchGridSection]);

    useEffect(() => {
        if (popupMarkerId && !markers.has(popupMarkerId)) {
            closeMarkerPopup();
        }
    }, [markers, popupMarkerId, closeMarkerPopup]);

    const connectMarkers = useCallback((markerIds: readonly string[]) => {
        if (markerIds.length < 2) {
            return false;
        }

        const coordinates: LonLat[] = [];
        for (const markerId of markerIds) {
            const marker = markersRef.current.get(markerId);
            if (!marker) {
                return false;
            }
            coordinates.push([marker.lon, marker.lat]);
        }

        const lineId = generateId();
        const lineData: LineData = { id: lineId, markerIds: [...markerIds] };
        const lineAdded = AppState.MapData.connectMarkers(markerIds, lineId);
        if (!lineAdded) {
            return false;
        }

        const lineFeature = new Feature({ geometry: new LineString(coordinates.map((coord) => fromLonLat(coord))) });
        const lineProps: LineFeature = { id: lineId, type: "line", markerIds: [...markerIds] };
        lineFeature.setId(lineId);
        lineFeature.setProperties(lineProps);
        lineFeature.setStyle(lineStyle());
        linesSourceRef.current.addFeature(lineFeature);

        AppContext.emit({ type: "lineAdded", lineId, markerIds: [...markerIds] });
        return true;
    }, [AppContext]);

    const clearLines = useCallback(() => {
        const lineIds = Array.from(linesRef.current.keys());
        const cleared = AppState.MapData.clearLines();
        if (!cleared) {
            return false;
        }
        linesSourceRef.current.clear();
        lineIds.forEach((lineId) => AppContext.emit({ type: "lineRemoved", lineId }));
        return true;
    }, [AppContext]);
    const mapDivRef = useRef<HTMLDivElement | null>(null);
    const mapRef = useRef<OLMap | null>(null);

    // Sources are the data backing vector layers (zones/markers/heat). Stored in refs to stay stable.
    // Sources
    const zonesSourceRef = useRef(new VectorSource());
    const markersSourceRef = useRef(new VectorSource());
    const linesSourceRef = useRef(new VectorSource());
    const heatSourceRef = useRef(new VectorSource());

    // Layers wrap sources and control rendering + visibility.
    // Layers
    const zonesLayerRef = useRef(new VectorLayer({ source: zonesSourceRef.current }));
    const markersLayerRef = useRef(new VectorLayer({ source: markersSourceRef.current }));
    const linesLayerRef = useRef(new VectorLayer({ source: linesSourceRef.current }));
    const heatLayerRef = useRef(
        new HeatmapLayer({
            source: heatSourceRef.current,
            blur: HEATMAP_CONFIG.blur,
            radius: HEATMAP_CONFIG.radius,
        })
    );

    // Popup overlay is a DOM element managed by OpenLayers (not React) for performance.
    // Popup overlay
    // Map initialization runs once (or when seeding inputs change) and sets up event handlers.
    // Initialize map
    useEffect(() => {
        if (!mapDivRef.current) return;

        const mapDiv = mapDivRef.current;
        const preventContextMenu = (e: MouseEvent) => e.preventDefault();
        mapDiv.addEventListener("contextmenu", preventContextMenu);

        const raster = new TileLayer({
            source: new XYZ({ url: TILE_URL, maxZoom: 19 }),
        });

        const view = new View({
            center: fromLonLat(DEFAULT_CENTER),
            zoom: DEFAULT_ZOOM,
        });

        const map = new OLMap({
            target: mapDiv,
            layers: [raster, heatLayerRef.current, zonesLayerRef.current, linesLayerRef.current, markersLayerRef.current],
            view,
        });

        // Create and configure zone popup overlay (plain HTML)
        const zonePopupEl = document.createElement("div");
        Object.assign(zonePopupEl.style, POPUP_STYLE);

        const zonePopup = new Overlay({
            element: zonePopupEl,
            positioning: "bottom-center",
            stopEvent: true,
            offset: [0, -14],
        });

        map.addOverlay(zonePopup);
        zonePopupElRef.current = zonePopupEl;
        zonePopupOverlayRef.current = zonePopup;

        // Create and configure marker popup overlay (React portal host)
        const markerPopupHost = document.createElement("div");
        markerPopupHost.style.pointerEvents = "auto";

        const markerPopup = new Overlay({
            element: markerPopupHost,
            positioning: "bottom-center",
            stopEvent: true,
            offset: [0, -14],
        });

        map.addOverlay(markerPopup);
        markerPopupHostRef.current = markerPopupHost;
        markerPopupOverlayRef.current = markerPopup;

        // Seed zones (use props or default)
        const zonesToSeed = seedZones ?? [
            {
                name: "Zone A",
                coordinates: [
                    [-84.42, 33.74],
                    [-84.36, 33.74],
                    [-84.36, 33.77],
                    [-84.42, 33.77],
                    [-84.42, 33.74],
                ] as LonLat[],
                riskScore: 82,
                reason: "N/A",
            },
        ];

        const seededZones = new globalThis.Map<string, ZoneData>();
        zonesToSeed.forEach((zone, index) => {
            const id = `zone-${index}`;
            const feature = new Feature(
                new Polygon([zone.coordinates.map((coord) => fromLonLat(coord))])
            );

            const zoneProps: ZoneFeature = {
                id,
                type: "zone",
                name: zone.name,
                riskScore: zone.riskScore,
                reason: zone.reason,
                owner: zone.owner,
                coordinates: zone.coordinates,
            };

            seededZones.set(id, {
                id,
                name: zone.name,
                coordinates: zone.coordinates,
                riskScore: zone.riskScore,
                reason: zone.reason,
                owner: zone.owner,
            });

            feature.setId(id);
            feature.setProperties(zoneProps);
            feature.setStyle(polygonRiskStyle(zone.name, zone.riskScore));
            zonesSourceRef.current.addFeature(feature);
        });
        AppState.MapData.setZones(seededZones);

        // Seed heat points (use props or default)
        const heatPointsToSeed = seedHeatPoints ?? [
            { lon: -84.395, lat: 33.755, weight: 0.9, name: "Incident Cluster 1" },
            { lon: -84.392, lat: 33.752, weight: 0.8, name: "Incident Cluster 1" },
            { lon: -84.388, lat: 33.754, weight: 0.7, name: "Incident Cluster 1" },
            { lon: -84.405, lat: 33.765, weight: 1.0, name: "Incident Cluster 2" },
            { lon: -84.401, lat: 33.763, weight: 0.8, name: "Incident Cluster 2" },
            { lon: -84.41, lat: 33.748, weight: 0.65, name: "Incident Cluster 3" },
        ];

        heatSourceRef.current.addFeatures(
            heatPointsToSeed.map((pt, i) => makeHeatPoint(`heat-${i}`, pt.lon, pt.lat, pt.weight, pt.name))
        );

        // Updates the "info" callback (zoom + center). Called on moveend and once at init.
        // Update HUD info
        const updateInfo = () => {
            const zoom = view.getZoom() ?? 0;
            const center = toLonLat(view.getCenter() ?? fromLonLat(DEFAULT_CENTER)) as LonLat;
            const centerLatLon: LatLon = [center[1], center[0]];

            onInfoRef.current?.({ zoom, centerLatLon });

        };

        map.on("moveend", updateInfo);
        updateInfo();

        // Left click:
        //  - If clicking an existing feature, show a popup and emit feature events.
        //  - Otherwise, optionally drop a marker (only when markers are visible).
        // Left click handler: show popup or drop marker
        const clickHandler = (evt: MapBrowserEvent<UIEvent>) => {
            const lonLat = toLonLat(evt.coordinate) as LonLat;
            const latLon: LatLon = [lonLat[1], lonLat[0]];
            onLastClickRef.current?.(latLon);

            const clickedFeature = map.forEachFeatureAtPixel(evt.pixel, (f) => f) as Feature | undefined;

            if (clickedFeature) {
                const props = clickedFeature.getProperties() as FeatureProperties;

                // Dispatch feature clicked event (lightweight - just coordinates and ID)
                onMapEventRef.current?.({
                    type: "featureClicked",
                    featureType: props.type,
                    featureId: props.id,
                    coordinates: latLon,
                });

                if (isMarkerFeature(props)) {
                    zonePopupOverlayRef.current?.setPosition(undefined);
                    openMarkerPopup(props.id);
                    return;
                }

                if (isZoneFeature(props)) {
                    // Dispatch zone clicked event (lightweight)
                    onMapEventRef.current?.({
                        type: "zoneClicked",
                        zoneId: props.id,
                        coordinates: latLon,
                    });

                    if (zonePopupElRef.current) { zonePopupElRef.current.innerHTML = createZonePopupHTML(props); }
                    zonePopupOverlayRef.current?.setPosition(evt.coordinate);
                    closeMarkerPopup();
                    return;
                }
            } else {
                zonePopupOverlayRef.current?.setPosition(undefined);
                closeMarkerPopup();
            }

            // Drop marker only if markers layer is visible
            if (!markersLayerRef.current.getVisible()) return;

            // Compute MGRS before adding to store
            const markerMgrs = mgrs.forward([lonLat[0], lonLat[1]], 5) as string;
            const markerId = generateId();
            const markerAdded = addMarkerData({
                id: markerId,
                lat: latLon[0],
                lon: latLon[1],
                mgrs: markerMgrs,
                timestamp: Date.now(),
                name: "",
                ownerRouteId: AppState.Navigation.getActiveRouteId(),
            }, true);
            if (!markerAdded) {
                return;
            }

            // Render on map (we already have the data, no need to query)
            const marker = new Feature({ geometry: new Point(fromLonLat(lonLat)) });

            const markerProps: MarkerFeature = {
                id: markerId,
                type: "marker",
                name: "Marker",
                lonLat,
                mgrs: markerMgrs,
            };

            marker.setId(markerId);
            marker.setProperties(markerProps);
            marker.setStyle(markerStyle());
            markersSourceRef.current.addFeature(marker);

            // Dispatch lightweight event
            onMapEventRef.current?.({
                type: "markerAdded",
                coordinates: latLon,
                markerId,
            });
        };

        // Right click:
        //  - If clicking a marker, delete it from the store + map source.
        //  - Zones/heat are currently not affected.
        // Right click handler: delete marker
        const contextMenuHandler = (evt: MapBrowserEvent<UIEvent>) => {
            if (!markersLayerRef.current.getVisible()) return;

            const clickedFeature = map.forEachFeatureAtPixel(evt.pixel, (f) => f) as Feature | undefined;
            if (!clickedFeature) return;

            const props = clickedFeature.getProperties() as FeatureProperties;
            if (!isMarkerFeature(props)) return;

            const markerId = props.id;
            const lonLat = props.lonLat;
            const latLon: LatLon = [lonLat[1], lonLat[0]];

            // Remove from local marker store
            if (!removeMarker(markerId)) {
                return;
            }

            // Remove from map
            markersSourceRef.current.removeFeature(clickedFeature);
            zonePopupOverlayRef.current?.setPosition(undefined);
            if (popupMarkerId === markerId) {
                closeMarkerPopup();
            }

            // Dispatch lightweight event
            onMapEventRef.current?.({
                type: "markerRemoved",
                markerId,
                coordinates: latLon,
            });
        };

        map.on("singleclick", clickHandler);
        map.on("contextmenu", contextMenuHandler);
        mapRef.current = map;

        // Cleanup removes OL listeners and DOM event handlers to avoid memory leaks.
        // Cleanup
        return () => {
            map.un("singleclick", clickHandler);
            map.un("contextmenu", contextMenuHandler);
            map.un("moveend", updateInfo);
            mapDiv.removeEventListener("contextmenu", preventContextMenu);
            map.setTarget(undefined);
            mapRef.current = null;
            zonePopupElRef.current = null;
            zonePopupOverlayRef.current = null;
            markerPopupHostRef.current = null;
            markerPopupOverlayRef.current = null;
        };
    }, [seedZones, seedHeatPoints]);

    // Keep marker count in sync with local marker state.
    useEffect(() => {
        onMarkersCount?.(markers.size);
    }, [markers.size, onMarkersCount]);

    // AI Generated: Remove rendered marker features that no longer exist in the store.
    useEffect(() => {
        const source = markersSourceRef.current;

        for (const feature of Array.from(source.getFeatures())) {
            const featureId = feature.getId();
            if (typeof featureId === "string" && !markers.has(featureId)) {
                source.removeFeature(feature);
                zonePopupOverlayRef.current?.setPosition(undefined);
                if (popupMarkerId === featureId) {
                    closeMarkerPopup();
                }

                // Dispatch lightweight event
                onMapEventRef.current?.({
                    type: "markerRemoved",
                    markerId: featureId,
                    coordinates: [0,0], // todo these are dummy coordinates, but we may not need the event anyways
                });
            }
        }
    }, [markers]);

    // AI Generated: Keep rendered line features synchronized with `state.lines` by
    // pruning removed lines and drawing any new lines created outside the map UI.
    useEffect(() => {
        const source = linesSourceRef.current;

        for (const feature of Array.from(source.getFeatures())) {
            const featureId = feature.getId();
            if (typeof featureId === "string" && !lines.has(featureId)) {
                source.removeFeature(feature);
            }
        }

        for (const [lineId, line] of lines.entries()) {
            if (source.getFeatureById(lineId)) {
                continue;
            }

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

            const lineFeature = new Feature({ geometry: new LineString(coordinates.map((coord) => fromLonLat(coord))) });
            const lineProps: LineFeature = { id: lineId, type: "line", markerIds: [...line.markerIds] };
            lineFeature.setId(lineId);
            lineFeature.setProperties(lineProps);
            lineFeature.setStyle(lineStyle());
            source.addFeature(lineFeature);
        }
    }, [lines, markers]);

    // AI Generated: Similar prune-only cleanup for zones.
    useEffect(() => {
        const source = zonesSourceRef.current;

        for (const feature of Array.from(source.getFeatures())) {
            const featureId = feature.getId();
            if (typeof featureId === "string" && !zones.has(featureId)) {
                source.removeFeature(feature);
            }
        }
    }, [zones]);

    // Layer visibility is driven by props; OL keeps layers mounted and we toggle visibility.
    // Layer visibility effects
    useEffect(() => {
        if (zonesLayerRef.current) {
            zonesLayerRef.current.setVisible(showZones);
        }
    }, [showZones]);

    useEffect(() => {
        if (markersLayerRef.current) {
            markersLayerRef.current.setVisible(showMarkers);
        }
        if (linesLayerRef.current) {
            linesLayerRef.current.setVisible(showMarkers);
        }
    }, [showMarkers]);

    useEffect(() => {
        if (heatLayerRef.current) {
            heatLayerRef.current.setVisible(showHeatIncidents);
        }
    }, [showHeatIncidents]);

    // Clear markers can be triggered by a parent "token" value changing.
    // Clear markers effect
    useEffect(() => {
        if (requestClearMarkers == null) return;

        // Clear from local marker state
        clearMarkers();

        // Clear from map
        markersSourceRef.current.clear();
        zonePopupOverlayRef.current?.setPosition(undefined);
        closeMarkerPopup();
    }, [requestClearMarkers, clearMarkers, closeMarkerPopup]);

    // "Go to" request: pan/zoom to a location, optionally dropping a marker.
    // Go to request effect
    useEffect(() => {
        if (!goToRequest || !mapRef.current) return;

        const { lat, lon, zoom = 15, dropMarker, mgrs: mgrsText } = goToRequest;
        const view = mapRef.current.getView();
        const coord = fromLonLat([lon, lat]);

        view.animate({ center: coord, zoom, duration: ANIMATION_DURATION });

        if (dropMarker && markersLayerRef.current.getVisible()) {
            const lonLat: LonLat = [lon, lat];

            // Compute or use provided MGRS
            const markerMgrs = mgrsText ?? (mgrs.forward(lonLat, 5) as string);

            // Add to local marker store
            const markerId = generateId();
            const markerAdded = addMarkerData({
                id: markerId,
                lat,
                lon,
                mgrs: markerMgrs,
                timestamp: Date.now(),
                name: "",
                ownerRouteId: AppState.Navigation.getActiveRouteId(),
            }, true);
            if (!markerAdded) {
                return;
            }

            // Render on map (we already have the data)
            const marker = new Feature({ geometry: new Point(coord) });

            const markerProps: MarkerFeature = {
                id: markerId,
                type: "marker",
                name: "Marker",
                lonLat,
                mgrs: markerMgrs,
            };

            marker.setId(markerId);
            marker.setProperties(markerProps);
            marker.setStyle(markerStyle());

            markersSourceRef.current.addFeature(marker);

            // Dispatch lightweight event
            onMapEventRef.current?.({
                type: "markerAdded",
                coordinates: [lat, lon],
                markerId,
            });
        }
    }, [goToRequest]);

    const popupMarker = popupMarkerId ? markers.get(popupMarkerId) : undefined;
    const popupGridSections = popupMarker?.mgrs ? gridSectionsByMgrs.get(popupMarker.mgrs) : undefined;
    const popupWeatherData = popupGridSections?.weather?.data;

    return (
        <div style={{ width: "100%", height: "100%", position: "relative" }}>
            <div ref={mapDivRef} style={{ width: "100%", height: "100%" }} />
            {popupMarker && markerPopupHostRef.current && createPortal(
                <MarkerPopup
                    marker={popupMarker}
                    anchored
                    tab={popupTab}
                    onTabChange={setPopupTab}
                    onClose={closeMarkerPopup}
                    weatherData={popupWeatherData}
                />,
                markerPopupHostRef.current
            )}
        </div>
    );
}





































