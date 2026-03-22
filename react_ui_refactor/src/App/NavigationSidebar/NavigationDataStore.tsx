import { DataStoreBase, StateInterfaceBase } from "../DataStore";

export interface NavigationState extends StateInterfaceBase {
    sidebarOpen: boolean;
}

export class NavigationDataStore extends DataStoreBase<NavigationState> {
    constructor() {
        super({name: 'Navigation', sidebarOpen: false});
    }

    openSidebar = (): boolean => {
        this.updateState(state => ({...state, sidebarOpen: true}));
        return true;
    }

    closeSidebar = (): boolean => {
        this.updateState(state => ({...state, sidebarOpen: false}));
        return true;
    }
}

declare global {
    interface IAppData {
        Navigation: NavigationDataStore;
    }
}