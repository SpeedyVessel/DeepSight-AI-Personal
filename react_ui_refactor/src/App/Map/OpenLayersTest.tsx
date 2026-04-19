import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import OLMap from "ol/Map.js";
import VectorLayer from "ol/layer/Vector.js";
import HeatmapLayer from "ol/layer/Heatmap.js";
import VectorSource from "ol/source/Vector.js";
import Overlay from "ol/Overlay.js";
import { fromLonLat } from "ol/proj.js";

import type { OpenLayersTestProps } from "./types";
import type { MarkerData } from "../types";
import { useDataStoreValue } from "../DataStore";
import MarkerPopup from "./components/MarkerPopup";
import type { SidebarResponse } from "../../API/API";
import { useGoToFeatureGroupRequest, useGoToRequest } from "./hooks/useGoToRequest";
import { useLayerVisibility } from "./hooks/useLayerVisibility";
import { useLineFeatureSync, useMarkerFeatureSync, useZoneFeaturePrune } from "./hooks/useFeatureSync";
import { useMapInitialization } from "./hooks/useMapInitialization";
import { HEATMAP_CONFIG } from "./utils/openLayersHelpers";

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

    const markers = useDataStoreValue("MapData", (state) => state.markers);
    const zones = useDataStoreValue("MapData", (state) => state.zones);
    const lines = useDataStoreValue("MapData", (state) => state.lines);
    const goToRequest = useDataStoreValue("MapData", (state) => state.goToRequest);
    const goToFeatureGroupRequest = useDataStoreValue("MapData", (state) => state.goToFeatureGroupRequest);
    const popupMarkerId = useDataStoreValue("MapData", (state) => state.selectedMarkerId);

    const [popupTab, setPopupTab] = useState(0);
    const [gridSectionsByMgrs, setGridSectionsByMgrs] = useState(new globalThis.Map<string, SidebarResponse>());

    const mapDivRef = useRef<HTMLDivElement | null>(null);
    const mapRef = useRef<OLMap | null>(null);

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

    const zonePopupElRef = useRef<HTMLDivElement | null>(null);
    const zonePopupOverlayRef = useRef<Overlay | null>(null);
    const markerPopupHostRef = useRef<HTMLDivElement | null>(null);
    const markerPopupOverlayRef = useRef<Overlay | null>(null);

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
                const sidebar: SidebarResponse = response as SidebarResponse;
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

    useMapInitialization({
        mapDivRef,
        mapRef,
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
        seedHeatPoints,
        onInfoRef,
        onLastClickRef,
        onMapEventRef,
        closeMarkerPopup,
        openMarkerPopup,
        addMarkerData,
        removeMarker,
    });

    useEffect(() => {
        onMarkersCount?.(markers.size);
    }, [markers.size, onMarkersCount]);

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

    useEffect(() => {
        if (requestClearMarkers == null) return;

        clearMarkers();
        markersSourceRef.current.clear();
        zonePopupOverlayRef.current?.setPosition(undefined);
        closeMarkerPopup();
    }, [requestClearMarkers, clearMarkers, closeMarkerPopup]);

    useGoToRequest(goToRequest, mapRef);
    useGoToFeatureGroupRequest(goToFeatureGroupRequest, mapRef, [markersSourceRef.current, zonesSourceRef.current, linesSourceRef.current, heatSourceRef.current]);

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
