import Feature from "ol/Feature";
import Point from "ol/geom/Point";
import Style from "ol/style/Style";
import Icon from "ol/style/Icon";
import Stroke from "ol/style/Stroke";
import Fill from "ol/style/Fill";
import Text from "ol/style/Text";
import { fromLonLat } from "ol/proj";

import type { HeatFeature, ZoneFeature, LonLat } from "../types";

// Central place for map constants and style factories used by hooks/components.
export const TILE_URL = "https://{a-d}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png?key=cb1_4hjh_1_7c557d11690e69aa6a3bfebe";
export const OFFLINE_TILE_URL = "/api/tiles/{z}/{x}/{y}.png";
export const DEFAULT_CENTER: LonLat = [0, 0];
export const DEFAULT_ZOOM = 2;
export const ANIMATION_DURATION = 650;

// Heatmap tuning used for incident intensity rendering.
export const HEATMAP_CONFIG = {
    //blur controls how spread out each heat point appears
    blur: 16,
    //Controls how large the influence area of each piracy incident is before blur is applied
    radius: 8,
} as const;

// Styling for the simple non-React zone popup overlay.
export const POPUP_STYLE = {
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

const RISK_COLORS = {
    high: { threshold: 80, fill: "rgba(255, 59, 48, 0.06)", stroke: "rgba(255, 59, 48, 1)" },
    medium: { threshold: 60, fill: "rgba(255, 149, 0, 0.05)", stroke: "rgba(255, 149, 0, 1)" },
    low: { threshold: 40, fill: "rgba(255, 204, 0, 0.04)", stroke: "rgba(255, 204, 0, 1)" },
    minimal: { threshold: 0, fill: "rgba(52, 199, 89, 0.035)", stroke: "rgba(52, 199, 89, 1)" },
} as const;

const PIN_SVG = `
<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 24 24">
  <path fill="#ff3b30" d="M12 2c-3.314 0-6 2.686-6 6c0 4.5 6 14 6 14s6-9.5 6-14c0-3.314-2.686-6-6-6z"/>
  <circle cx="12" cy="8" r="2.3" fill="#ffffff"/>
</svg>
`;

const SELECTED_PIN_SVG = `
<svg xmlns="http://www.w3.org/2000/svg" width="42" height="42" viewBox="0 0 24 24">
  <path
    fill="#2196f3"
    stroke="#ffffff"
    stroke-width="1.5"
    d="M12 2c-3.314 0-6 2.686-6 6c0 4.5 6 14 6 14s6-9.5 6-14c0-3.314-2.686-6-6-6z"
  />
  <circle cx="12" cy="8" r="2.3" fill="#ffffff"/>
</svg>
`;

function svgDataUri(svg: string): string {
    return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg.trim())}`;
}

export function generateId(): string {
    return crypto.randomUUID();
}

// Shared marker pin style for map-created marker features.
export function markerStyle(): Style {
    return new Style({
        image: new Icon({
            src: svgDataUri(PIN_SVG),
            anchor: [0.5, 1],
            scale: 1,
        }),
    });
}

export function selectedMarkerStyle(): Style {
    return new Style({
        image: new Icon({
            src: svgDataUri(SELECTED_PIN_SVG),
            anchor: [0.5, 1],
            scale: 1.2,
        }),
        zIndex: 10000,
    });
}

// Shared style for route/connection lines.
export function lineStyle(): Style {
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

export function polygonRiskStyle(name: string, score: number): Style {
    const isUnevaluated = score === 0;

    return new Style({
        stroke: new Stroke({
            width: 2,
            color: isUnevaluated
                ? "rgba(30, 144, 255, 1)"
                : getRiskColor(score, "stroke"),
        }),

        fill: new Fill({
            color: isUnevaluated
                ? "rgba(30, 144, 255, 0.08)"
                : getRiskColor(score, "fill"),
        }),

        text: !isUnevaluated
            ? new Text({
                text: `${name}\nRisk ${score}`,
                font: "bold 12px system-ui, sans-serif",
                fill: new Fill({ color: "rgba(0,0,0,0.9)" }),
                stroke: new Stroke({ color: "rgba(255,255,255,0.95)", width: 3 }),
                offsetY: -6,
            })
            : undefined,
    });
}

export function makeHeatPoint(id: string, lon: number, lat: number, weight: number, name?: string): Feature {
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

export function createZonePopupHTML(zone: ZoneFeature): string {
    return `
    <div style="font-weight:800; margin-bottom:6px;">${zone.name}</div>
    <div style="margin-bottom:6px;">Risk Score: <b>${zone.riskScore}</b></div>
    ${zone.reason ? `<div style="margin-bottom:6px;">Reason: ${zone.reason}</div>` : ""}
    ${zone.owner ? `<div style="opacity:.85;">Owner: ${zone.owner}</div>` : ""}
  `;
}

