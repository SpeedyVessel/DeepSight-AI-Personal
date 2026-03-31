import { DataStoreBase, StateInterfaceBase } from "../DataStore";
import { AppEventBase, AppSidebar, AppSidebarVisibilityChangedEvent, MarkerData } from "../types";

export interface Route {
    routeName: string;
    routeId: string;
}

export interface NavigationState extends StateInterfaceBase {
    sidebarOpen: boolean;
    newRouteDialogOpen: boolean;
    routes: Route[];
    openRouteIndex: number;
}

export interface NewRouteEvent extends AppEventBase<'newRoute'>{
    route: Route;
}

export interface RemoveRouteEvent extends AppEventBase<'removeRoute'>{
    routeId: string;
}

export interface NavigationEventMap {
    'appSidebarVisibilityChanged': AppSidebarVisibilityChangedEvent;
    'newRoute': NewRouteEvent;
    'removeRoute': RemoveRouteEvent;
}

export enum AddRouteError {
    BlankName = "Route name can't be blank!",
    DuplicateName = "Route with name already exists!"
}

export enum RemoveRouteError {
    UnknownRoute = "Route with given ID doesn't exist!"
}

export enum SetActiveRouteError {
    UnknownRoute = "Route with given ID doesn't exist!"
}

export enum SetRouteNameError {
    BlankName = "Route name can't be blank!",
    UnknownRoute = "Route with given ID doesn't exist!"
}

export class NavigationDataStore extends DataStoreBase<NavigationState, NavigationEventMap> {
    private constructor() {
        super({name: 'Navigation', sidebarOpen: false, newRouteDialogOpen: false, routes: [], openRouteIndex: -1});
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

    getActiveRoute = (): Route | null => {
        const state = this.getState();
        // AI-detected bugfix: stale or corrupted indices should not read past the routes array.
        if(state.openRouteIndex < 0 || state.openRouteIndex >= state.routes.length) return null;
        return state.routes[state.openRouteIndex];
    }

    getActiveRouteId = (): "default" | string => {
        const activeRoute = this.getActiveRoute();
        return activeRoute ? activeRoute.routeId : "default";
    }

    doesRouteWithNameExist = (name: string): boolean => {
        return this.getState().routes.some(r => r.routeName === name);
    }

    getNewRouteDialogOpen = (): boolean => {
        return this.getState().newRouteDialogOpen;
    }

    addRoute = (routeName: string, makeActive = true): AddRouteError | void => {
        if(!routeName) return AddRouteError.BlankName;
        if(this.doesRouteWithNameExist(routeName)) return AddRouteError.DuplicateName;
        const newRoute: Route = {
            routeName,
            routeId: crypto.randomUUID()
        }
        this.updateState(state => ({...state, routes: [...state.routes, newRoute], openRouteIndex: makeActive ? state.routes.length : state.openRouteIndex}));
        this.emitEvent({type: 'newRoute', route: newRoute});
    }

    removeRoute = (routeId: string): RemoveRouteError | void => {
        const routeIndex = this.getState().routes.findIndex(r => r.routeId === routeId);
        if(routeIndex === -1) return RemoveRouteError.UnknownRoute;
        this.updateState(state => {
            const newRoutes = [...state.routes];
            newRoutes.splice(routeIndex, 1);
            return {...state, routes: newRoutes, openRouteIndex: state.openRouteIndex === routeIndex ? -1 : state.openRouteIndex > routeIndex ? state.openRouteIndex - 1 : state.openRouteIndex};
        });
        this.emitEvent({type: 'removeRoute', routeId});
    }

    setNewRouteDialogOpen = (open: boolean) => {
        this.updateState(state => ({...state, newRouteDialogOpen: open}));
    }

    setActiveRoute = (routeId: string): SetActiveRouteError | void => {
        const routeIndex = this.getState().routes.findIndex(r => r.routeId === routeId);
        if(routeIndex === -1) return SetActiveRouteError.UnknownRoute;
        this.updateState(state => ({...state, openRouteIndex: routeIndex}));
    }

    toggleActiveRoute = (routeId: string): SetActiveRouteError | void => {
        const routeIndex = this.getState().routes.findIndex(r => r.routeId === routeId);
        if(routeIndex === -1) return SetActiveRouteError.UnknownRoute;
        this.updateState(state => ({...state, openRouteIndex: state.openRouteIndex === routeIndex ? -1 : routeIndex}));
    }

    setRouteName = (routeId: string, newName: string): SetRouteNameError | void => {
        if(!newName) return SetRouteNameError.BlankName;
        const routeIndex = this.getState().routes.findIndex(r => r.routeId === routeId);
        if(routeIndex === -1) return SetRouteNameError.UnknownRoute;
        this.updateState(state => {
            const newRoutes = [...state.routes];
            newRoutes[routeIndex] = {...newRoutes[routeIndex], routeName: newName};
            return {...state, routes: newRoutes};
        });
    }

    static initialize() {
        super.initialize(new NavigationDataStore());
    }
}

declare global {
    interface IAppState {
        readonly Navigation: NavigationDataStore;
    }
}
