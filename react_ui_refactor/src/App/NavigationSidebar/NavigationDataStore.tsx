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

    openSidebar = () => {
        if(this.getState().sidebarOpen) return;
        this.updateState(state => ({...state, sidebarOpen: true}));
        this.emitEvent({type: 'appSidebarVisibilityChanged', sidebar: AppSidebar.Navigation, visible: true});
    }

    closeSidebar = () => {
        if(!this.getState().sidebarOpen) return;
        this.updateState(state => ({...state, sidebarOpen: false}));
        this.emitEvent({type: 'appSidebarVisibilityChanged', sidebar: AppSidebar.Navigation, visible: false});
    }

    isSidebarOpen = (): boolean => { return this.getState().sidebarOpen; }

    static initialize() {
        super.initialize(new NavigationDataStore());
    }
}

declare global {
    interface IAppState {
        readonly Navigation: NavigationDataStore;
    }
}