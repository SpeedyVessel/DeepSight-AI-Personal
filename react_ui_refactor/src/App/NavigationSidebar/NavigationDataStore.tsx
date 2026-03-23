import { DataStoreBase, StateInterfaceBase } from "../DataStore";
import { AppSidebar, AppSidebarVisibilityChangedEvent } from "../types";

export interface NavigationState extends StateInterfaceBase {
    sidebarOpen: boolean;
}

export interface NavigationEventMap {
    'appSidebarVisibilityChanged': AppSidebarVisibilityChangedEvent
}

export class NavigationDataStore extends DataStoreBase<NavigationState, NavigationEventMap> {
    private constructor() {
        super({name: 'Navigation', sidebarOpen: false});
    }

    openSidebar = (): boolean => {
        this.updateState(state => ({...state, sidebarOpen: true}));
        this.emitEvent({type: 'appSidebarVisibilityChanged', sidebar: AppSidebar.Navigation, visible: true});
        return true;
    }

    closeSidebar = (): boolean => {
        this.updateState(state => ({...state, sidebarOpen: false}));
        this.emitEvent({type: 'appSidebarVisibilityChanged', sidebar: AppSidebar.Navigation, visible: false});
        return true;
    }

    isOpen = (): boolean => { return this.getState().sidebarOpen; }

    static initialize() {
        super.initialize(new NavigationDataStore());
    }
}

declare global {
    interface IAppState {
        Navigation: NavigationDataStore;
    }
}