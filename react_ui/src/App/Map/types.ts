// Coordinate types (tuples stay as types)
export type LonLat = [number, number]; // [lon, lat] - OpenLayers order
export type LatLon = [number, number]; // [lat, lon] - User-friendly order

// Feature property interfaces - Discriminated unions (strongly typed)
export interface MarkerFeature {
  id: string;
  type: 'marker';
  name: string;
  lonLat: LonLat;
  mgrs: string | null;
}

export interface ZoneFeature {
  id: string;
  type: 'zone';
  name: string;
  riskScore: number;
  reason?: string;
  owner?: string;
  coordinates: LonLat[];
}

export interface HeatFeature {
  id: string;
  type: 'heat';
  name: string;
  weight: number;
  lonLat: LonLat;
}

export interface LineFeature {
  id: string;
  type: 'line';
  markerIds: readonly string[];
}

export type FeatureProperties = MarkerFeature | ZoneFeature | HeatFeature | LineFeature;

// Map event interfaces - Lightweight events (just coordinates, query store for details)
export interface MarkerAddedEvent {
  type: 'markerAdded';
  coordinates: LatLon;
  markerId: string;
}

export interface MarkerRemovedEvent {
  type: 'markerRemoved';
  markerId: string;
  coordinates: LatLon;
}

export interface LineAddedEvent {
  type: 'lineAdded';
  lineId: string;
  markerIds: readonly string[];
}

export interface LineRemovedEvent {
  type: 'lineRemoved';
  lineId: string;
}

export interface ZoneClickedEvent {
  type: 'zoneClicked';
  zoneId: string;
  coordinates: LatLon;
}

export interface FeatureClickedEvent {
  type: 'featureClicked';
  featureType: 'marker' | 'zone' | 'heat' | 'line';
  featureId: string;
  coordinates: LatLon;
}

export type MapEvent = MarkerAddedEvent | MarkerRemovedEvent | LineAddedEvent | LineRemovedEvent | ZoneClickedEvent | FeatureClickedEvent;

// Map info interface
export interface OLInfo {
  zoom: number;
  centerLatLon: LatLon;
}

// Go to request interface
export interface GoToRequest {
  lat: number;
  lon: number;
  zoom?: number;
}

export interface GoToFeatureGroupRequest {
  featureIds: readonly string[];
}

// Seed data interfaces
export interface SeedZone {
  name: string;
  coordinates: LonLat[];
  riskScore: number;
  reason?: string;
  owner?: string;
}

export interface SeedHeatPoint {
  lon: number;
  lat: number;
  weight: number;
  name?: string;
}

// Props for OpenLayersTest component
export interface OpenLayersTestProps {
  showZones: boolean;
  showMarkers: boolean;
  showHeatIncidents: boolean;
  onInfo?: (info: OLInfo) => void;
  onLastClick?: (latLon: LatLon | null) => void;
  onMarkersCount?: (count: number) => void;
  onMapEvent?: (event: MapEvent) => void;
  requestClearMarkers?: number;
  seedZones?: SeedZone[];
  seedHeatPoints?: SeedHeatPoint[];
}

// Type guards for discriminated unions
export function isMarkerFeature(props: FeatureProperties): props is MarkerFeature {
  return props.type === 'marker';
}

export function isZoneFeature(props: FeatureProperties): props is ZoneFeature {
  return props.type === 'zone';
}

export function isHeatFeature(props: FeatureProperties): props is HeatFeature {
  return props.type === 'heat';
}

