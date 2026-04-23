import { useEffect } from "react";
import type { RefObject } from "react";

import type OLMap from "ol/Map";
import { fromLonLat } from "ol/proj";

import { ANIMATION_DURATION } from "../utils/openLayersHelpers";
import { GoToFeatureGroupRequest, GoToRequest } from "../types";
import VectorSource from "ol/source/Vector";
import { extend, Extent } from "ol/extent";

// Pans/zooms to a single coordinate request issued by MapDataStore.
export function useGoToRequest(goToRequest: GoToRequest | undefined, mapRef: RefObject<OLMap | null>): void {
    useEffect(() => {
        if (!goToRequest || !mapRef.current) return;

        const { lat, lon, zoom = 15 } = goToRequest;
        const view = mapRef.current.getView();
        const coord = fromLonLat([lon, lat]);

        view.animate({ center: coord, zoom, duration: ANIMATION_DURATION });
    }, [goToRequest, mapRef]);
}

// Fits the map viewport to a group of feature ids across multiple OL sources.
export function useGoToFeatureGroupRequest(goToFeatureGroupRequest: GoToFeatureGroupRequest | undefined, mapRef: RefObject<OLMap | null>, sources: VectorSource[]): void {
    useEffect(() => {
        if (!goToFeatureGroupRequest || !mapRef.current) return;
        const searchIds = new Set(goToFeatureGroupRequest.featureIds);
        let extent: Extent | undefined = undefined;
        for(const source of sources) {
            if(searchIds.size === 0) break;
            for(const featureId of searchIds) {
                const feature = source.getFeatureById(featureId);
                if(feature) {
                    const geometry = feature.getGeometry();
                    if(!geometry) {
                        console.warn("Feature with id " + featureId + " has no geometry, skipping in goToFeatureGroupRequest");
                        continue;
                    }

                    extent = extent ? extend(extent, geometry.getExtent()) : geometry.getExtent();
                    searchIds.delete(featureId);
                }
            }
        }
        if(!extent) return;

        // Extra top padding prevents the top overlay from covering fitted content.
        mapRef.current.getView().fit(extent, { duration: ANIMATION_DURATION, padding: [200, 50, 50, 50] });
    }, [goToFeatureGroupRequest, mapRef]);
}