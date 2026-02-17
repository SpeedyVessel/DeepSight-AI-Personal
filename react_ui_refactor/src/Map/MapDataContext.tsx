/**
 * MapDataContext
 *
 * Centralized in-memory store for map-related entities (markers, zones, etc.).
 * The main goal here is to keep OpenLayers rendering and React UI in sync without
 * forcing prop-drilling through multiple layers.
 */

import React, { createContext, useContext, useState, useCallback, useEffect, useRef, ReactNode } from 'react';
import * as mgrs from 'mgrs';

// Interfaces
//
// Note: these are intentionally simple and serializable. They are used both
// by UI components and by the OpenLayers integration layer.
export interface MarkerData {
    id: string;
    lat: number;
    lon: number;
    mgrs: string;
    timestamp: number;
}

export interface ZoneData {
    id: string;
    name: string;
    coordinates: Array<[number, number]>; // [lon, lat]
    riskScore: number;
    reason?: string;
    owner?: string;
}

interface MapDataContextType {
    // Markers
    markers: Map<string, MarkerData>;
    addMarker: (lat: number, lon: number, mgrsText?: string) => string;
    removeMarker: (id: string) => void;
    getMarker: (id: string) => MarkerData | undefined;
    getAllMarkers: () => MarkerData[];
    clearMarkers: () => void;

    // Zones
    zones: Map<string, ZoneData>;
    getZone: (id: string) => ZoneData | undefined;
    getAllZones: () => ZoneData[];
}

// The context is nullable so `useMapData()` can throw a friendly error when
// used outside of the provider.
const MapDataContext = createContext<MapDataContextType | null>(null);

// Helper to generate unique IDs
//
// IDs only need to be unique for the lifetime of the session; combining time + random
// is plenty here and avoids pulling in a heavier UUID dependency.
function generateId(prefix: string): string {
    return `${prefix}-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

export function MapDataProvider({ children }: { children: ReactNode }) {
    const [markers, setMarkers] = useState(new Map<string, MarkerData>());
    const [zones, setZones] = useState(new Map<string, ZoneData>());

    // Use refs to always have latest state without causing re-renders.
    //
    // Why: callbacks like `getMarker()` are passed around and should stay stable.
    // Using refs lets us read the latest Maps without re-creating callbacks on every update.
    const markersRef = useRef(markers);
    const zonesRef = useRef(zones);

    // Keep refs in sync with EVERY update
    markersRef.current = markers;
    zonesRef.current = zones;

    // Marker operations - now stable (don't depend on markers state)
    const addMarker = useCallback((lat: number, lon: number, mgrsText?: string) => {
        const id = generateId('marker');
        const markerMgrs = mgrsText ?? (mgrs.forward([lon, lat], 5) as string);

        const markerData: MarkerData = {
            id,
            lat,
            lon,
            mgrs: markerMgrs,
            timestamp: Date.now(),
        };

        // Always create a new Map instance so React state updates are picked up reliably.
        setMarkers(prev => new Map(prev).set(id, markerData));
        return id;
    }, []);

    const removeMarker = useCallback((id: string) => {
        setMarkers(prev => {
            const next = new Map(prev);
            next.delete(id);
            return next;
        });
    }, []);

    const getMarker = useCallback((id: string) => {
        return markersRef.current.get(id);
    }, []); 

    const getAllMarkers = useCallback(() => {
        return Array.from(markersRef.current.values());
    }, []); 

    const clearMarkers = useCallback(() => {
        setMarkers(new Map());
    }, []);

    // Zone operations
    const getZone = useCallback((id: string) => {
        return zonesRef.current.get(id);
    }, []); 

    const getAllZones = useCallback(() => {
        return Array.from(zonesRef.current.values());
    }, []); 

    const value: MapDataContextType = {
        markers,
        addMarker,
        removeMarker,
        getMarker,
        getAllMarkers,
        clearMarkers,
        zones,
        getZone,
        getAllZones,
    };

    return (
        <MapDataContext.Provider value={value}>
            {children}
        </MapDataContext.Provider>
    );
}

// Custom hook to use the context
//
// Throws early to catch configuration mistakes (e.g., forgetting the provider).
// This is nicer than returning undefined and failing somewhere deeper.
export function useMapData() {
    const context = useContext(MapDataContext);
    if (!context) {
        throw new Error('useMapData must be used within a MapDataProvider');
    }
    return context;
}
