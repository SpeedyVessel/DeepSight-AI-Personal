import { useEffect } from "react";
import type { MutableRefObject, RefObject } from "react";
import * as mgrs from "mgrs";

import OLMap from "ol/Map";
import View from "ol/View";
import {defaults as defaultControls} from "ol/control/defaults"
import TileLayer from "ol/layer/Tile";
import VectorLayer from "ol/layer/Vector";
import HeatmapLayer from "ol/layer/Heatmap";
import XYZ from "ol/source/XYZ";
import VectorSource from "ol/source/Vector";
import Feature from "ol/Feature";
import Point from "ol/geom/Point";
import Polygon from "ol/geom/Polygon";
import Draw from "ol/interaction/Draw";
import Overlay from "ol/Overlay";
import { fromLonLat, toLonLat } from "ol/proj";
import type MapBrowserEvent from "ol/MapBrowserEvent";

import type {
    FeatureProperties,
    LatLon,
    LonLat,
    MapEvent,
    MarkerFeature,
    OpenLayersTestProps,
    ZoneFeature,
} from "../types";
import { isMarkerFeature, isZoneFeature } from "../types";
import type { MarkerData, ZoneData } from "../../types";
import {
    DEFAULT_CENTER,
    DEFAULT_ZOOM,
    POPUP_STYLE,
    TILE_URL,
    OFFLINE_TILE_URL,
    createZonePopupHTML,
    generateId,
    //makeHeatPoint,
    markerStyle,
    polygonRiskStyle,
} from "../utils/openLayersHelpers";

let ignoreMapClicksUntil = 0;
// Creates the OpenLayers map instance, seeds initial features, and wires
// click/context-menu behavior. This runs once and cleans up on unmount.
interface UseMapInitializationParams {
    mapDivRef: RefObject<HTMLDivElement | null>;
    mapRef: MutableRefObject<OLMap | null>;
    geofenceDrawRef: MutableRefObject<Draw | null>;
    pendingGeofenceNameRef: MutableRefObject<string>;
    geofenceDrawingEnabled: boolean;
    zonesSourceRef: MutableRefObject<VectorSource>;
    markersSourceRef: MutableRefObject<VectorSource>;
    linesSourceRef: MutableRefObject<VectorSource>;
    heatSourceRef: MutableRefObject<VectorSource>;
    zonesLayerRef: MutableRefObject<VectorLayer<VectorSource>>;
    markersLayerRef: MutableRefObject<VectorLayer<VectorSource>>;
    linesLayerRef: MutableRefObject<VectorLayer<VectorSource>>;
    heatLayerRef: MutableRefObject<HeatmapLayer>;
    zonePopupElRef: MutableRefObject<HTMLDivElement | null>;
    zonePopupOverlayRef: MutableRefObject<Overlay | null>;
    markerPopupHostRef: MutableRefObject<HTMLDivElement | null>;
    markerPopupOverlayRef: MutableRefObject<Overlay | null>;
    seedZones: OpenLayersTestProps["seedZones"];
    //seedHeatPoints: OpenLayersTestProps["seedHeatPoints"];
    onInfoRef: MutableRefObject<OpenLayersTestProps["onInfo"]>;
    onLastClickRef: MutableRefObject<OpenLayersTestProps["onLastClick"]>;
    onMapEventRef: MutableRefObject<OpenLayersTestProps["onMapEvent"]>;
    closeMarkerPopup: () => void;
    openMarkerPopup: (markerId: string) => void;
    addMarkerData: (markerData: MarkerData) => boolean;
    removeMarker: (id: string) => boolean;
    maybeFetchGridSection: (mgrsText?: string | null) => void;
    setSelectedZoneId: (id: string | null) => void;
}

export function useMapInitialization(params: UseMapInitializationParams): void {
    const {
        mapDivRef,
        mapRef,
        pendingGeofenceNameRef,
        geofenceDrawRef,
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
        //seedHeatPoints,
        onInfoRef,
        onLastClickRef,
        onMapEventRef,
        closeMarkerPopup,
        openMarkerPopup,
        addMarkerData,
        removeMarker,
        maybeFetchGridSection,
        setSelectedZoneId,
    } = params;

    useEffect(() => {
        if (!mapDivRef.current) return;

        const mapDiv = mapDivRef.current;
        const preventContextMenu = (e: MouseEvent) => e.preventDefault();
        mapDiv.addEventListener("contextmenu", preventContextMenu);

        // Base layer + overlays are added in draw order (bottom -> top). + offline 
        
        const useOfflineTiles = new URLSearchParams(window.location.search).get("tiles") === "offline";

        console.log("Offline mode:", useOfflineTiles);
        console.log("Current URL:", window.location.href);

        const raster = new TileLayer({
            source: new XYZ({
                url: useOfflineTiles
                    ? OFFLINE_TILE_URL
                    : TILE_URL,

                maxZoom: useOfflineTiles ? 3 : 19,
            }),
        });

        console.log(
            "Selected tile URL:",
            useOfflineTiles ? OFFLINE_TILE_URL : TILE_URL
        );

        const view = new View({
            center: fromLonLat(DEFAULT_CENTER),
            zoom: useOfflineTiles
            ? 2 : DEFAULT_ZOOM,
            maxZoom: useOfflineTiles ? 3 : 19,
        });

        const map = new OLMap({
            target: mapDiv,
            layers: [
                raster,
                heatLayerRef.current,
                zonesLayerRef.current,
                linesLayerRef.current,
                markersLayerRef.current,
            ],
            view,

            // Remove the small gray buttons for zooming and rotating (the overlay
            // covers them anyways)
            controls: defaultControls({
                zoom: false,
                rotate: false
            })
        });

        //Creates a variable that will remember the coordinate where the user first started drawing the geofence
        let geofenceStartCoordinate: number[] | null = null;
        const geofenceDraw = new Draw({
            //Tells OpenLayers where the finished drawn feature should be stored
            source: zonesSourceRef.current,
            //Tells OpenLayers the user is drawing a polygon
            type: "Polygon",
            //Sets a 25-pixel snapping tolerance for draw interaction
            snapTolerance: 25,
            //Prevents map's normal click handlers from also reacting to clicks while draw interaction is active
            stopClick: true,

            //Defines a custom rule for when the polygon is allowed to finish, this checks if the starting coordinate has been recorded for the 2nd time
            finishCondition: (event) => {
                if (!geofenceStartCoordinate){
                    return false;
                }

                //Converts the saved starting coordinate from map coordinates into screen pixel coordinates
                const startPixel = map.getPixelFromCoordinate(geofenceStartCoordinate);
                //Gets current mouse/event location in pixels
                const currentPixel = event.pixel;

                //Calculates the horizontal and vertical pixel difference, then uses distance formula
                const dx = startPixel[0] - currentPixel[0];
                const dy = startPixel[1] - currentPixel[1];
                const distance = Math.sqrt(dx * dx + dy * dy)

                //Only allows the polygon to finish if current mouse location is within 25 pixels of the starting point
                return distance <= 25;
            },
        });

        //Registers a listener that runs when the user begins drawing a polygon
        geofenceDraw.on("drawstart", (event) => {
            //Gets the geometry of the feature currently being drawn
            const geometry = event.feature.getGeometry() as Polygon;
            //Gets polygon coordinates
            const coordinates = geometry.getCoordinates()[0];
            //Takes the first point in the outer ring and saves a copy of it
            geofenceStartCoordinate = [...coordinates[0]];
        })
        //Registers a listener that runs when the polygon has successfully finished drawing
        geofenceDraw.on("drawend", (event) => {
            //Gets the completed polygon geometry
            const geometry = event.feature.getGeometry() as Polygon;
            //Gets the outer polygon ring, loops through each polygon point. Each point is then converted from map projection into normal coordinates
            const coordinates = geometry
                .getCoordinates()[0]
                .map((coord) => toLonLat(coord) as LonLat);

            //Generates a unique identifier for this geofence
            const zoneId = crypto.randomUUID();
            //Creates the application-level object representing the geofence
            const zone: ZoneData = {
                id: zoneId,
                name: pendingGeofenceNameRef.current,
                coordinates,
                riskScore: 0,
            };
            //Adds the new geofence into your application's map state
            AppState.MapData.addZone(zone);
            //Assigns the same unique ID to the OpenLayers feature
            event.feature.setId(zoneId);
            //Adds custome metadata directly onto the OpenLayers feature
            event.feature.setProperties({
                id: zoneId,
                type: "zone",
                name: zone.name,
                riskScore: zone.riskScore,
                coordinates: zone.coordinates,
            } as ZoneFeature);
            
            //Resets the saved starting point now that drawing has finished
            geofenceStartCoordinate = null;
            //Sets short cooldown after drawing finishes to prevent the final click used to close the polygon from also triggering another map action
            ignoreMapClicksUntil = Date.now() + 500;
            //Broadcasts a custome browser event
            window.dispatchEvent(new CustomEvent("geofenceDrawingFinished"));
            //Prints completed zone object to the browser console
            console.log("Saved geofence:", zone);
        });
        //Registers a listener that allows the user to cancel drawing a polygon
        geofenceDraw.on("drawabort", () => {
            geofenceStartCoordinate = null;
        })

        geofenceDraw.setActive(false);
        map.addInteraction(geofenceDraw);
        geofenceDrawRef.current = geofenceDraw;

        // Two OL overlays: one for simple zone HTML, one React portal host for marker popup.
        const zonePopupEl = document.createElement("div");
        Object.assign(zonePopupEl.style, POPUP_STYLE);
        zonePopupEl.addEventListener("contextmenu", (event) => {
            event.preventDefault();
            zonePopupOverlayRef.current?.setPosition(undefined);
        });

        const zonePopup = new Overlay({
            element: zonePopupEl,
            positioning: "bottom-center",
            stopEvent: true,
            offset: [0, -14],
        });

        map.addOverlay(zonePopup);
        zonePopupElRef.current = zonePopupEl;
        zonePopupOverlayRef.current = zonePopup;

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

        // Seed initial zones/heat points from props (used for demos/tests/bootstrap).
        const zonesToSeed = seedZones ?? [];

        zonesSourceRef.current.clear();
        heatSourceRef.current.clear();

        const seededZones = new globalThis.Map<string, ZoneData>();
        zonesToSeed.forEach((zone, index) => {
            const id = `zone-${index}`;
            const feature = new Feature(new Polygon([zone.coordinates.map((coord) => fromLonLat(coord))]));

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

        // const heatPointsToSeed = seedHeatPoints ?? [];

        // heatSourceRef.current.addFeatures(
        //     heatPointsToSeed.map((pt, i) => makeHeatPoint(`heat-${i}`, pt.lon, pt.lat, pt.weight, pt.name))
        // );

        const updateInfo = () => {
            const zoom = view.getZoom() ?? 0;
            const center = toLonLat(view.getCenter() ?? fromLonLat(DEFAULT_CENTER)) as LonLat;
            const centerLatLon: LatLon = [center[1], center[0]];
            onInfoRef.current?.({ zoom, centerLatLon });
        };

        map.on("moveend", updateInfo);
        updateInfo();

        // @ts-expect-error - OL typings are wrong about event type
        let selectedMarkerId: string | null = null;
        const clickHandler = (evt: MapBrowserEvent<UIEvent>) => {
            if (Date.now() < ignoreMapClicksUntil){
                return;
            }
            const lonLat = toLonLat(evt.coordinate) as LonLat;
            const latLon: LatLon = [lonLat[1], lonLat[0]];
            onLastClickRef.current?.(latLon);
            if (geofenceDrawRef.current?.getActive()){
                return;
            }

            // Resolve the feature under the cursor for this interaction.
            const clickedFeature = map.forEachFeatureAtPixel(evt.pixel, (f) => f) as Feature | undefined;

            if (clickedFeature) {
                const props = clickedFeature.getProperties() as FeatureProperties;

                onMapEventRef.current?.({
                    type: "featureClicked",
                    featureType: props.type,
                    featureId: props.id,
                    coordinates: latLon,
                } as MapEvent);

                if (isMarkerFeature(props)) {
                    zonePopupOverlayRef.current?.setPosition(undefined);

                    // First click: select marker and update top MGRS field.
                    if (selectedMarkerId !== props.id) {
                        selectedMarkerId = props.id;

                        closeMarkerPopup();

                        AppState.Navigation.focusMarker(props.id);

                        return;
                    }

                    // Second click on same marker: open popup.
                    openMarkerPopup(props.id);

                    return;
                }

                if (isZoneFeature(props)) {
                    setSelectedZoneId(props.id);
                    onMapEventRef.current?.({
                        type: "zoneClicked",
                        zoneId: props.id,
                        coordinates: latLon,
                    } as MapEvent);

                    if (zonePopupElRef.current) {
                        zonePopupElRef.current.innerHTML = createZonePopupHTML(props);
                    }
                    zonePopupOverlayRef.current?.setPosition(evt.coordinate);
                    closeMarkerPopup();
                    return;
                }
                // Don't create a marker when clicking other feature types.
                if (props.type === "heat" || props.type === "line") return; 
            } else {
                selectedMarkerId = null;
                zonePopupOverlayRef.current?.setPosition(undefined);
                closeMarkerPopup();
            }

            // Respect marker-layer visibility: hidden marker layer disables add/remove interactions.
            if (!markersLayerRef.current.getVisible()) return;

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
            });
            if (!markerAdded) {
                return;
            }
            maybeFetchGridSection(markerMgrs);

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

            onMapEventRef.current?.({
                type: "markerAdded",
                coordinates: latLon,
                markerId,
            } as MapEvent);
        };

        // Right-click removes a marker directly from both store and OL layer.
        // @ts-expect-error - OL typings are wrong about event type
        const contextMenuHandler = (evt: MapBrowserEvent<UIEvent>) => {
            // Respect marker-layer visibility: hidden marker layer disables add/remove interactions.
            if (!markersLayerRef.current.getVisible()) return;

            // Resolve the feature under the cursor for this interaction.
            const clickedFeature = map.forEachFeatureAtPixel(evt.pixel, (f) => f) as Feature | undefined;
            if (!clickedFeature) return;

            const props = clickedFeature.getProperties() as FeatureProperties;
            if (!isMarkerFeature(props)) return;

            const markerId = props.id;
            const lonLat = props.lonLat;
            const latLon: LatLon = [lonLat[1], lonLat[0]];

            if (!removeMarker(markerId)) {
                return;
            }

            markersSourceRef.current.removeFeature(clickedFeature);
            zonePopupOverlayRef.current?.setPosition(undefined);
            closeMarkerPopup();

            onMapEventRef.current?.({
                type: "markerRemoved",
                markerId,
                coordinates: latLon,
            } as MapEvent);
        };

        // Left-click: select existing feature OR add marker on empty space.
        map.on("singleclick", clickHandler);
        // Right-click: remove marker when one is under the cursor.
        // @ts-expect-error - OL typings are wrong about event type
        map.on("contextmenu", contextMenuHandler);
        mapRef.current = map;

        // Full teardown prevents leaked map handlers/overlays when component unmounts.
        return () => {
            map.un("singleclick", clickHandler);
            // @ts-expect-error - OL typings are wrong about event type
            map.un("contextmenu", contextMenuHandler);
            map.un("moveend", updateInfo);
            mapDiv.removeEventListener("contextmenu", preventContextMenu);
            map.removeInteraction(geofenceDraw);
            geofenceDrawRef.current = null;
            map.setTarget(undefined);
            mapRef.current = null;
            zonePopupElRef.current = null;
            zonePopupOverlayRef.current = null;
            markerPopupHostRef.current = null;
            markerPopupOverlayRef.current = null;
        };
        //initialization effects depedencies:
    }, [
        mapDivRef,
        mapRef,
        geofenceDrawRef,
        pendingGeofenceNameRef,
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
        //seedHeatPoints,
        onInfoRef,
        onLastClickRef,
        onMapEventRef,
        closeMarkerPopup,
        openMarkerPopup,
        addMarkerData,
        removeMarker,
        maybeFetchGridSection,
        setSelectedZoneId,
    ]);
}

