import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import OLMap from "ol/Map";
import VectorLayer from "ol/layer/Vector";
import HeatmapLayer from "ol/layer/Heatmap";
import VectorSource from "ol/source/Vector";
import Cluster from "ol/source/Cluster";

import Overlay from "ol/Overlay";
import { fromLonLat } from "ol/proj";
import Draw from "ol/interaction/Draw";

import type { OpenLayersTestProps } from "./types";
import type { MarkerData } from "../types";
import { useDataStoreValue } from "../DataStore";
import MarkerPopup from "./components/MarkerPopup";
import type { GridSections } from "../../API/API";
import { useGoToFeatureGroupRequest, useGoToRequest } from "./hooks/useGoToRequest";
import { useLayerVisibility } from "./hooks/useLayerVisibility";
import { useLineFeatureSync, useMarkerFeatureSync, useZoneFeaturePrune } from "./hooks/useFeatureSync";
import { useMapInitialization } from "./hooks/useMapInitialization";
import { HEATMAP_CONFIG } from "./utils/openLayersHelpers";
import { makeHeatPoint } from "./utils/openLayersHelpers";

import { Style, Circle as CircleStyle, Fill, Stroke, Text } from 'ol/style';
import Feature from 'ol/Feature';
import Point from 'ol/geom/Point';

// OpenLayersTest coordinates map lifecycle, store synchronization, and popup rendering.
// State stays in data stores; this component keeps OpenLayers in sync with that state.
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
        seedZones,
        seedHeatPoints,
    } = props;

    // Reactive slices from MapData; these drive feature reconciliation hooks.
    const markers = useDataStoreValue("MapData", (state) => state.markers);
    const zones = useDataStoreValue("MapData", (state) => state.zones);
    const lines = useDataStoreValue("MapData", (state) => state.lines);
    const incidents = useDataStoreValue("MapData", (state) => state.incidents);
    const goToRequest = useDataStoreValue("MapData", (state) => state.goToRequest);
    const goToFeatureGroupRequest = useDataStoreValue("MapData", (state) => state.goToFeatureGroupRequest);
    const popupMarkerId = useDataStoreValue("MapData", (state) => state.selectedMarkerId);

    const [popupTab, setPopupTab] = useState(0);
    const [gridSectionsByMgrs, setGridSectionsByMgrs] = useState(new globalThis.Map<string, GridSections>());
    const [geofenceDrawingEnabled, setGeofenceDrawingEnabled] = useState(false);
    const [selectedZoneId, setSelectedZoneId] = useState<string | null>(null);

    const mapDivRef = useRef<HTMLDivElement | null>(null);
    const mapRef = useRef<OLMap | null>(null);
    const geofenceDrawRef = useRef<Draw | null>(null);
    const pendingGeofenceNameRef = useRef<string>("Geofence");

    // Stable OpenLayers sources/layers are kept in refs so they survive rerenders.
    const zonesSourceRef = useRef(new VectorSource());
    const markersSourceRef = useRef(new VectorSource());
    const linesSourceRef = useRef(new VectorSource());
    const heatSourceRef = useRef(new VectorSource());

    const zonesLayerRef = useRef(new VectorLayer({ source: zonesSourceRef.current }));
    const markersLayerRef = useRef(new VectorLayer({ source: markersSourceRef.current, style: null }));
    const linesLayerRef = useRef(new VectorLayer({ source: linesSourceRef.current, style: null }));
    const heatLayerRef = useRef(
        new HeatmapLayer({
            source: heatSourceRef.current,
            blur: HEATMAP_CONFIG.blur,
            radius: HEATMAP_CONFIG.radius,
        })
    );
    const incidentsSourceRef = useRef(new VectorSource());

    const incidentsClusterSourceRef = useRef(
        new Cluster({
            distance: 35,
            source: incidentsSourceRef.current
        })
    );
    const incidentsLayerRef = useRef(new VectorLayer({
        source: incidentsClusterSourceRef.current,

        style: (feature) => {
            const clusteredFeatures =
                feature.get("features") ?? [];

            const count = clusteredFeatures.reduce(
                (total: number, childFeature: Feature) => {
                    return total + (
                        childFeature.get("incidentCount") ?? 1
                    );
                },
                0
            );

            const zoom =
                mapRef.current?.getView().getZoom() ?? 0;

            return new Style({
                image: new CircleStyle({
                    radius:
                        count > 99 ? 12 :
                        count > 19 ? 11 :
                        count > 4 ? 9 :
                        count > 1 ? 7 :
                        4,

                    fill: new Fill({
                        color: '#ff0000'
                    }),

                    stroke: new Stroke({
                        color: '#ffffff',
                        width: 1.5
                    })
                }),

                text: count > 1
                    ? new Text({
                        text: String(count),
                        fill: new Fill({
                            color: '#ffffff'
                        })
                    })
                    : undefined
            });
        },

        zIndex: 10
    }));

    const zonePopupElRef = useRef<HTMLDivElement | null>(null);
    const zonePopupOverlayRef = useRef<Overlay | null>(null);
    const markerPopupHostRef = useRef<HTMLDivElement | null>(null);
    const markerPopupOverlayRef = useRef<Overlay | null>(null);

    // Mirror mutable values in refs for OpenLayers callbacks that outlive a render frame.
    const markersRef = useRef(markers);
    const onInfoRef = useRef(onInfo);
    const onLastClickRef = useRef(onLastClick);
    const onMapEventRef = useRef(onMapEvent);
    const gridSectionsByMgrsRef = useRef(gridSectionsByMgrs);
    const gridSectionInFlightRef = useRef(new Set<string>());

    markersRef.current = markers;
    onInfoRef.current = onInfo;
    onLastClickRef.current = onLastClick;
    onMapEventRef.current = onMapEvent;
    gridSectionsByMgrsRef.current = gridSectionsByMgrs;

    const addMarkerData = useCallback((markerData: MarkerData) => {
        return AppState.MapData.addMarker(
            markerData.lat,
            markerData.lon,
            markerData.ownerRouteId,
            markerData.name,
            markerData.mgrs,
            markerData.id,
            markerData.timestamp
        );
    }, []);

    const removeMarker = useCallback((id: string) => {
        return AppState.MapData.removeMarker(id);
    }, []);

    const clearMarkers = useCallback(() => {
        const cleared = AppState.MapData.clearMarkers();
        if (!cleared) {
            return false;
        }

        linesSourceRef.current.clear();
        return true;
    }, []);

    const closeMarkerPopup = useCallback(() => {
        AppState.MapData.setSelectedMarkerId(undefined);
        setPopupTab(0);
        markerPopupOverlayRef.current?.setPosition(undefined);
    }, []);

    
    // Loads sidebar weather/risk data lazily per marker MGRS and caches results.
    const maybeFetchGridSection = useCallback((mgrsText?: string | null) => {
        if (!mgrsText || !globalThis.Endpoint?.getGridSections) {
            return;
        }

        if (gridSectionsByMgrsRef.current.has(mgrsText) || gridSectionInFlightRef.current.has(mgrsText)) {
            return;
        }

        gridSectionInFlightRef.current.add(mgrsText);
        void globalThis.Endpoint.getGridSections(mgrsText)
            .then((response) => {
                const sidebar: GridSections = response as GridSections;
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

    // One-time OL map/layer/event wiring lives in this hook.
    useMapInitialization({
        mapDivRef,
        mapRef,
        geofenceDrawRef,
        pendingGeofenceNameRef,
        geofenceDrawingEnabled,
        zonesSourceRef,
        markersSourceRef,
        linesSourceRef,
        heatSourceRef,
        zonesLayerRef,
        markersLayerRef,
        linesLayerRef,
        heatLayerRef,
        zonePopupElRef,
        zonePopupOverlayRef,
        markerPopupHostRef,
        markerPopupOverlayRef,
        seedZones,
        onInfoRef,
        onLastClickRef,
        onMapEventRef,
        closeMarkerPopup,
        openMarkerPopup,
        addMarkerData,
        removeMarker,
        maybeFetchGridSection,
        setSelectedZoneId,
    });

    useEffect(() => {
        onMarkersCount?.(markers.size);
    }, [markers.size, onMarkersCount]);

    // Reconcile store state -> OpenLayers features.
    useMarkerFeatureSync({
        markers,
        source: markersSourceRef.current,
        popupMarkerId,
        closeMarkerPopup,
        zonePopupOverlayRef,
        onMapEventRef,
    });

    useLineFeatureSync({
        lines,
        markers,
        source: linesSourceRef.current,
    });

    useZoneFeaturePrune(zones, zonesSourceRef.current);

    useLayerVisibility({
        showZones,
        showMarkers,
        showHeatIncidents,
        zonesLayer: zonesLayerRef,
        markersLayer: markersLayerRef,
        linesLayer: linesLayerRef,
        heatLayer: heatLayerRef,
    });

    // Parent passes an incrementing clear token. Any token change clears map state once.
    useEffect(() => {
        if (requestClearMarkers == null) return;

        clearMarkers();
        markersSourceRef.current.clear();
        zonePopupOverlayRef.current?.setPosition(undefined);
        closeMarkerPopup();
    }, [requestClearMarkers, clearMarkers, closeMarkerPopup]);

    useEffect(() => {
        geofenceDrawRef.current?.setActive(geofenceDrawingEnabled);
    }, [geofenceDrawingEnabled]);
    // Camera commands are emitted by stores and consumed here.
    useGoToRequest(goToRequest, mapRef);
    useGoToFeatureGroupRequest(goToFeatureGroupRequest, mapRef, [markersSourceRef.current, zonesSourceRef.current, linesSourceRef.current, heatSourceRef.current]);

    //This effect connects map component to the geofence controls through custom browser events
    useEffect(() => {
        //Defines a function that will turn on when React state controlling geofence drawing is on
        const startDrawing = (event: Event) => {
            const customEvent = event as CustomEvent<{ name?: string }>;

            pendingGeofenceNameRef.current =
                customEvent.detail?.name?.trim() || "Geofence";

            setGeofenceDrawingEnabled(true);
        };
        //Defines a function that runs when geofence drawing is canceled
        const cancelDrawing = () => {
            geofenceDrawRef.current?.abortDrawing();
            setGeofenceDrawingEnabled(false);
        };
        //Defines a function hat runs after a geofence has successfully finished drawing
        const finishDrawing = () => {
            setGeofenceDrawingEnabled(false);
        };

        //Adds browser-level event listener for when a geofence is started, canceled, or finished
        window.addEventListener("startGeofenceDrawing", startDrawing);
        window.addEventListener("cancelGeofenceDrawing", cancelDrawing);
        window.addEventListener("geofenceDrawingFinished", finishDrawing);
        //A cleanup function that runs when a component is removed or unmounted. Is used to unregister all browser event listeners that were added earlier
        return () => {
            window.removeEventListener("startGeofenceDrawing", startDrawing);
            window.removeEventListener("cancelGeofenceDrawing", cancelDrawing);
            window.removeEventListener("geofenceDrawingFinished", finishDrawing);
        };
    }, []);
    // Popup content is derived from selected marker id and cached sidebar payloads.
    const popupMarker = popupMarkerId ? markers.get(popupMarkerId) : undefined;
    const popupGridSections = popupMarker?.mgrs ? gridSectionsByMgrs.get(popupMarker.mgrs) : undefined;
    const popupWeatherData = popupGridSections?.weather?.data;

    // Mount the layer to the map independently
    useEffect(() => {
        if (!mapRef.current) return;
        const map = mapRef.current;
        map.addLayer(incidentsLayerRef.current);
        return () => { map.removeLayer(incidentsLayerRef.current); };
    }, []);

    // Keep the red dots synchronized with the MapData store
    useEffect(() => {
        const source = incidentsSourceRef.current;

        source.clear();
        incidentsClusterSourceRef.current.refresh();

        if (!incidents || incidents.length === 0) {
            return;
        }

        const grouped = new Map<
            string,
            {
                lon: number;
                lat: number;
                count: number;
            }
        >();

        for (const inc of incidents) {
            // Find the marker this incident belongs to
            const parentMarker = markers.get(inc.parentMarkerId);

            // Do not render incidents belonging to a hidden/deactivated route marker
            if (parentMarker?.hidden) {
                continue;
            }

            const key = `${inc.lon},${inc.lat}`;

            const existing = grouped.get(key);

            if (existing) {
                existing.count++;
            } else {
                grouped.set(key, {
                    lon: inc.lon,
                    lat: inc.lat,
                    count: 1
                });
            }
        }

        const features = Array.from(grouped.values()).map(group => {
            return new Feature({
                geometry: new Point(
                    fromLonLat([group.lon, group.lat])
                ),

                incidentCount: group.count
            });
        });

        source.addFeatures(features);
        incidentsClusterSourceRef.current.refresh();
    }, [incidents, markers]);

    useEffect(() => {
        //Gets the current OpenLayers map
        const map = mapRef.current;
        if (!map) {
            return;
        }

        //Gets the OpenLayers View, which contains information such as zoom level
        const view = map.getView();
        
        //Creates a function that recalculates how large/blurry the heatmap should be
        const updateHeatmapScale = () => {
            //Gets current map zoom
            const zoom = view.getZoom() ?? 0;

            //Sets starting values
            let radius = 16;
            let blur = 8;

            if (zoom < 4) {
                radius = 8;
                blur = 8;
            } else if (zoom < 6) {
                radius = 12;
                blur = 12;
            } else if (zoom < 8) {
                radius = 16;
                blur = 16;
            } else {
                radius = 20;
                blur = 20;
            }

            //Applies the newly selected values to the OpenLayers heatmap layer
            heatLayerRef.current.setRadius(radius);
            heatLayerRef.current.setBlur(blur);

            //Prints current values in the browser. Only enable if adjustable scaling
            /*
            console.log(
                `Heatmap zoom ${zoom.toFixed(1)}: radius=${radius}, blur=${blur}`
            );
            */
        };

        //Runs immediately once so heatmap starts with correct values for current zoom
        updateHeatmapScale();

        //OpenLayers uses change:resolution when the user zooms, so every time the zoom changes,
        //updateHeatmapScale() runs again
        view.on(
            "change:resolution",
            updateHeatmapScale
        );

        //Removes event listener when component is disabled so old listeners aren't left running
        return () => {
            view.un(
                "change:resolution",
                updateHeatmapScale
            );
        };
    }, []);
    //Effect for heatmap layer to seed initial heat points when the component mounts or when seedHeatPoints changes
    //When new incident data arrives, only the heatmap source is updated. 
    useEffect(() => {
        heatSourceRef.current.clear();
        const features = (seedHeatPoints ?? []).map((point, index) =>
            makeHeatPoint(
                `heat-${index}`,
                point.lon,
                point.lat,
                point.weight,
                point.name
            )
        );
        heatSourceRef.current.addFeatures(features);
        console.log("Heat features added:", heatSourceRef.current.getFeatures().length);
    }, [seedHeatPoints]);

    useEffect(() => {
        const map = mapRef.current;
        if (!map) return;

        const view = map.getView();

        const updateClusterDistance = () => {
            const rawZoom = view.getZoom() ?? 0;
            const zoom = Math.round(rawZoom * 10) / 10;

            let distance = 0;

            if (zoom < 5) {
                distance = 35;
            } else if (zoom < 7) {
                distance = 22;
            } else if (zoom < 8.5) {
                distance = 12;
            } else {
                distance = 0;
            }

            /*console.log(
                "[INCIDENT CLUSTER] zoom:",
                zoom,
                "distance:",
                distance
            );
            */
            incidentsClusterSourceRef.current.setDistance(distance);
        };

        updateClusterDistance();

        view.on("change:resolution", updateClusterDistance);

        return () => {
            view.un("change:resolution", updateClusterDistance);
        };
    }, []);

    return (
        <div style={{ width: "100%", height: "100%", position: "relative" }}>

            <div ref={mapDivRef} style={{ width: "100%", height: "100%" }} />
            {/*Means legend will only appear while the heatmap is turned on*/}
            {showHeatIncidents && (
                <div
                    style={{
                        //Sets position on the map
                        position: "absolute",
                        right: 20,
                        bottom: 20,
                        //Keeps it above the map
                        zIndex: 1000,

                        width: 220,
                        padding: "12px 14px",
                        borderRadius: 8,
                        background: "rgba(20, 20, 20, 0.88)",
                        color: "white",
                        border: "1px solid rgba(255,255,255,0.2)",
                        boxShadow: "0 4px 12px rgba(0,0,0,0.35)",
                        fontSize: 13,
                        //Makes it so this doesn't intercept mouse clicks or dragging on the map
                        pointerEvents: "none",
                    }}
                >
                    <div
                        style={{
                            fontWeight: 600,
                            fontSize: 15,
                            marginBottom: 8,
                        }}
                    >
                        Piracy Risk Heatmap
                    </div>

                    <div
                        style={{
                            height: 14,
                            borderRadius: 4,
                            marginBottom: 6,
                            background:
                                "linear-gradient(to right, green, yellow, orange, red)",
                        }}
                    />

                    <div
                        style={{
                            display: "grid",
                            gridTemplateColumns: "repeat(4, 1fr)",
                            fontSize: 10,
                            marginBottom: 10,
                            textAlign: "center",
                        }}
                    >
                        <span>None</span>
                        <span>Threatened</span>
                        <span>Minor</span>
                        <span>Serious</span>
                    </div>

                    <div
                        style={{
                            fontSize: 12,
                            lineHeight: 1.4,
                            opacity: 0.9,
                        }}
                    >
                        Heat intensity represents relative piracy risk based on
                        incident density and severity.
                    </div>

                    <div
                        style={{
                            fontSize: 11,
                            lineHeight: 1.4,
                            opacity: 0.7,
                            marginTop: 6,
                        }}
                    >
                        Severity is based on violence level, including number 
                        of injuries and deaths.
                    </div>
                </div>
            )}
            {popupMarker && (
                <MarkerPopup
                    marker={popupMarker}
                    tab={popupTab}
                    onTabChange={setPopupTab}
                    onClose={closeMarkerPopup}
                    weatherData={popupWeatherData}
                />
            )}
        </div>
    );
}