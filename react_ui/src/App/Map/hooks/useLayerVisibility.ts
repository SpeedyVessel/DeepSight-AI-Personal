import { useEffect } from "react";
import type { RefObject } from "react";

import type VectorLayer from "ol/layer/Vector";
import type HeatmapLayer from "ol/layer/Heatmap";

interface LayerVisibilityParams {
    showZones: boolean;
    showMarkers: boolean;
    showHeatIncidents: boolean;
    zonesLayer: RefObject<VectorLayer | null>;
    markersLayer: RefObject<VectorLayer | null>;
    linesLayer: RefObject<VectorLayer | null>;
    heatLayer: RefObject<HeatmapLayer | null>;
}

// Applies UI visibility toggles to OL layers.
// Lines follow marker visibility because they are route context for markers.
export function useLayerVisibility(params: LayerVisibilityParams): void {
    const { showZones, showMarkers, showHeatIncidents, zonesLayer, markersLayer, linesLayer, heatLayer } = params;

    useEffect(() => {
        zonesLayer.current?.setVisible(showZones);
    }, [showZones, zonesLayer]);

    useEffect(() => {
        markersLayer.current?.setVisible(showMarkers);
        linesLayer.current?.setVisible(showMarkers);
    }, [showMarkers, markersLayer, linesLayer]);

    useEffect(() => {
        heatLayer.current?.setVisible(showHeatIncidents);
    }, [showHeatIncidents, heatLayer]);
}
