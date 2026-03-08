import { createContext, useContext, useEffect, useMemo, useRef } from "react";
import { IAppContext, ChatSidebarCommands, NavigationSidebarCommands, AppEvents } from "./types";
import { EventBus } from "../Helpers";

const AppContext = createContext<IAppContext | null>(null);
const AppEventBus = new EventBus<AppEvents>();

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
        // strong typing is somewhat lost here due to TS constraints, but it works on the public facing context
        on: (eventType, callback: (event: any) => void) => { return AppEventBus.on(eventType, callback) }, 
        off: (eventType, callback: (event: any) => void) => { return AppEventBus.off(eventType, callback) },
        emit: (event) => { return AppEventBus.emit(event) },
    }), []);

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