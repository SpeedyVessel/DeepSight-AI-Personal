import { useEffect } from "react";
import type { RefObject } from "react";

import type OLMap from "ol/Map.js";
import { fromLonLat } from "ol/proj.js";

import { ANIMATION_DURATION } from "../utils/openLayersHelpers";

interface GoToRequest {
    lat: number;
    lon: number;
    zoom?: number;
}

export function useGoToRequest(goToRequest: GoToRequest | undefined, mapRef: RefObject<OLMap | null>): void {
    useEffect(() => {
        if (!goToRequest || !mapRef.current) return;

        const { lat, lon, zoom = 15 } = goToRequest;
        const view = mapRef.current.getView();
        const coord = fromLonLat([lon, lat]);

        view.animate({ center: coord, zoom, duration: ANIMATION_DURATION });
    }, [goToRequest, mapRef]);
}
