import { useEffect } from "react";
import type { RefObject } from "react";

import type OLMap from "ol/Map.js";
import { fromLonLat } from "ol/proj.js";

import { ANIMATION_DURATION } from "../utils/openLayersHelpers";
import { GoToFeatureGroupRequest, GoToRequest } from "../types";
import VectorSource from "ol/source/Vector";
import { extend, Extent } from "ol/extent";

export function useGoToRequest(goToRequest: GoToRequest | undefined, mapRef: RefObject<OLMap | null>): void {
    useEffect(() => {
        if (!goToRequest || !mapRef.current) return;

        const { lat, lon, zoom = 15 } = goToRequest;
        const view = mapRef.current.getView();
        const coord = fromLonLat([lon, lat]);

        view.animate({ center: coord, zoom, duration: ANIMATION_DURATION });
    }, [goToRequest, mapRef]);
}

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

        mapRef.current.getView().fit(extent, { duration: ANIMATION_DURATION, padding: [200, 50, 50, 50] }); // 200 is a guestimate to account for the top overlay
    }, [goToFeatureGroupRequest, mapRef]);
}