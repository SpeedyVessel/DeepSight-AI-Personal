import { createContext, useContext, useMemo, useRef } from "react";
import { IAppContext, ChatSidebarCommands, NavigationSidebarCommands, AppEvents } from "./types";
import { EventBus } from "../Helpers/EventBus";

const AppContext = createContext<IAppContext | null>(null);
const AppEventBus = new EventBus<AppEvents>();

export const useAppContext = () => {
    const context = useContext(AppContext);
    if (!context) {
        throw new Error("useAppContext must be used within an AppContextProvider");
    }
    return context;
}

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
        emit: (event: any) => { return AppEventBus.emit(event) },
    }), []);

    return (
        <AppContext.Provider value={contextImpl}>
            {children}
        </AppContext.Provider>
    )
}