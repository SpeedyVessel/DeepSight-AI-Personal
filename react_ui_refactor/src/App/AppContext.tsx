import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import * as mgrs from "mgrs";
import { IAppContext, ChatSidebarCommands, NavigationSidebarCommands, AppEvents, MarkerData, ZoneData } from "./types";
import { EventBus } from "../Helpers";

const AppContext = createContext<IAppContext | null>(null);
const AppEventBus = new EventBus<AppEvents>();

function generateId(prefix: string): string {
    return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 11)}`;
}

// Returns the app context, which includes command handlers for various app-level actions (e.g. opening/closing sidebars) 
// and an event bus for emitting/listening to app-wide events.
export const useAppContext = () => {
    const context = useContext(AppContext);
    if (!context) {
        throw new Error("useAppContext must be used within an AppContextProvider");
    }
    return context;
}

// Provider for AppContext, should wrap the entire app. Manages the implementations of app-level commands and provides the event bus.
export function AppContextProvider({ children }: { children: React.ReactNode }) {
    const navSidebarImplRef = useRef<NavigationSidebarCommands | null>(null);
    const chatSidebarImplRef = useRef<ChatSidebarCommands | null>(null);
    const [markers, setMarkers] = useState(new Map<string, MarkerData>());
    const [zones] = useState(new Map<string, ZoneData>());

    const markersRef = useRef(markers);
    const zonesRef = useRef(zones);
    markersRef.current = markers;
    zonesRef.current = zones;

    const addMarker = useCallback((lat: number, lon: number, mgrsText?: string) => {
        const id = generateId("marker");
        const markerMgrs = mgrsText ?? (mgrs.forward([lon, lat], 5) as string);

        const markerData: MarkerData = {
            id,
            lat,
            lon,
            mgrs: markerMgrs,
            timestamp: Date.now(),
        };

        setMarkers((prev) => new Map(prev).set(id, markerData));
        return id;
    }, []);

    const removeMarker = useCallback((id: string) => {
        setMarkers((prev) => {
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

    const getZone = useCallback((id: string) => {
        return zonesRef.current.get(id);
    }, []);

    const getAllZones = useCallback(() => {
        return Array.from(zonesRef.current.values());
    }, []);

    const contextImpl = useMemo<IAppContext>(() => ({
        NavigationSidebar: {
            open: () => navSidebarImplRef.current?.open() ?? false,
            close: () => navSidebarImplRef.current?.close() ?? false,
            register: (impl: NavigationSidebarCommands) => {
                navSidebarImplRef.current = impl;
                return () => {
                    if (navSidebarImplRef.current === impl) {
                        navSidebarImplRef.current = null;
                    }
                }
            }
        },
        ChatSidebar: {
            open: () => chatSidebarImplRef.current?.open() ?? false,
            close: () => chatSidebarImplRef.current?.close() ?? false,
            register: (impl: ChatSidebarCommands) => {
                chatSidebarImplRef.current = impl;
                return () => {
                    if (chatSidebarImplRef.current === impl) {
                        chatSidebarImplRef.current = null;
                    }
                }
            }
        },
        MapData: {
            markers,
            addMarker,
            removeMarker,
            getMarker,
            getAllMarkers,
            clearMarkers,
            zones,
            getZone,
            getAllZones,
        },
        // strong typing is somewhat lost here due to TS constraints, but it works on the public facing context
        on: (eventType, callback: (event: any) => void) => { return AppEventBus.on(eventType, callback) }, 
        off: (eventType, callback: (event: any) => void) => { return AppEventBus.off(eventType, callback) },
        emit: (event) => { return AppEventBus.emit(event) },
    }), [markers, zones, addMarker, removeMarker, getMarker, getAllMarkers, clearMarkers, getZone, getAllZones]);

    return (
        <AppContext.Provider value={contextImpl}>
            {children}
        </AppContext.Provider>
    )
}

// Custom hook for subscribing to app events. Automatically handles unsubscribing when the component unmounts or the event type changes.
// Equivalent to calling useAppContext().on(...) in a useEffect, but more convenient and less error prone.
export function useAppEvent<K extends keyof AppEvents>(eventType: K, callback: (event: AppEvents[K]) => void) {
    const ctx = useAppContext();
    const callbackRef = useRef(callback);
    callbackRef.current = callback;

    useEffect(() => {
        return ctx.on(eventType, (event) => callbackRef.current(event));
    }, [eventType, ctx])
}
