import { flattenMarker, flattenRoute } from "../../Helpers/Serialization";
import { DataStoreBase, StateInterfaceBase } from "../DataStore";
import { AppEventBase, AppSidebar, AppSidebarVisibilityChangedEvent, DeepReadonly, MarkerData } from "../types";

// Object that describes a route.
export interface Route {
    // The name of the route.
    readonly routeName: string;

    // The ID of the route.
    readonly routeId: string;
}

// State object type for navigation data store.
export interface NavigationState extends StateInterfaceBase {
    // Whether the sidebar is open.
    readonly sidebarOpen: boolean;

    // Whether the NewRouteDialog is open.
    readonly newRouteDialogOpen: boolean;

    // The list of routes.
    readonly routes: DeepReadonly<Route[]>;

    // The index of the route currently isolated on the map.
    readonly openRouteIndex: number;
}

// Event object for when a new route is added.
export interface NewRouteEvent extends AppEventBase<'newRoute'>{
    // The created route.
    readonly route: Route;
}

// Event object for when a route is removed
export interface RemoveRouteEvent extends AppEventBase<'removeRoute'>{
    // The ID of the removed route.
    readonly routeId: string;
}

// Event object for when a marker is panned to from the route planner
export interface FocusMarkerEvent extends AppEventBase<'focusMarker'>{
    // The ID of the marker that's getting panned to.
    readonly markerId: string;
}

// Event object for when a route is renamed.
export interface RouteNameChangedEvent extends AppEventBase<'routeNameChanged'>{
    // The ID of the route that was renamed.
    readonly routeId: string;

    // The new name of the route.
    readonly newName: string;
}

// Event map for navigation data store.
export interface NavigationEventMap {
    'appSidebarVisibilityChanged': AppSidebarVisibilityChangedEvent;
    'newRoute': NewRouteEvent;
    'removeRoute': RemoveRouteEvent;
    'focusMarker': FocusMarkerEvent;
    'routeNameChanged': RouteNameChangedEvent;
}

// Enum for errors returned from addRoute
export enum AddRouteError {
    BlankName = "Route name can't be blank!",
    DuplicateName = "Route with name already exists!"
}

// Enum for errors returned from removeRoute
export enum RemoveRouteError {
    UnknownRoute = "Route with given ID doesn't exist!"
}

// Enum for errors returned from setActiveRoute or toggleActiveRoute
export enum SetActiveRouteError {
    UnknownRoute = "Route with given ID doesn't exist!"
}

// Enum for errors returned from setRouteName
export enum SetRouteNameError {
    BlankName = "Route name can't be blank!",
    UnknownRoute = "Route with given ID doesn't exist!",
    DuplicateName = "Route with name already exists!"
}

// Data store for the navigation domain. 
// Currently only holds the state for the route planner and sidebar, but can be expanded to include other navigation-related features in the future.
export class NavigationDataStore extends DataStoreBase<NavigationState, NavigationEventMap> {
    private constructor() {
        super({name: 'Navigation', sidebarOpen: false, newRouteDialogOpen: false, routes: [], openRouteIndex: -1});
    }

    // AI-generated helper: sync the visibility of markers on the map with the currently active route. Should be called after any command that changes the active route or the markers in a route.
    private syncRouteVisibility = () => {
        AppState.MapData.isolateRoute(this.getVisibleRouteId());
    }

    // Sidebar open/close commands and getters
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

    // Exports the routes and markers as a JSON.
    exportData = () => {
        const free_markers = AppState.MapData.getAllMarkers().filter(v => v.ownerRouteId === 'default'); // Gathers all non-route markers.
        const routes = {
            routes: this.getState().routes.map(r => flattenRoute(r.routeId)),
            freeMarkers: free_markers.map(m => flattenMarker(m.id))
        };
        const blob = new Blob([JSON.stringify(routes, undefined, 4)], {type: 'application/json'});
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `navigation_data_${new Date().toISOString()}.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }

    isSidebarOpen = (): boolean => { return this.getState().sidebarOpen; }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variables 'openRouteIndex' and 'routes'.) 
    // Get the currently active route, or null if no route is active. Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components should use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getActiveRoute = (): Route | null => {
        const state = this.getState();
        // AI-detected bugfix: stale or corrupted indices should not read past the routes array.
        if(state.openRouteIndex < 0 || state.openRouteIndex >= state.routes.length) return null;
        return state.routes[state.openRouteIndex];
    }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variables 'openRouteIndex' and 'routes'.) 
    // Get the ID of the currently active route, or "default" if no route is active. 
    // This is useful for components that need to associate data with a route but don't need the full route object.
    getActiveRouteId = (): "default" | string => {
        const activeRoute = this.getActiveRoute();
        return activeRoute ? activeRoute.routeId : "default";
    }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variables 'openRouteIndex' and 'routes'.)
    // Get the ID of the route currently selected for visibility filtering, or undefined when all markers/routes should be shown (no active route).
    getVisibleRouteId = (): string | undefined => {
        return this.getActiveRoute()?.routeId;
    }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variable 'routes'.) 
    // Checks to see if a route with the given name already exists. Route names must be unique.
    doesRouteWithNameExist = (name: string): boolean => {
        return this.getState().routes.some(r => r.routeName === name);
    }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variable 'newRouteDialogOpen'.) 
    // Checks to see if the 'new route' dialog is currently open.
    getNewRouteDialogOpen = (): boolean => {
        return this.getState().newRouteDialogOpen;
    }

    // Adds a new route with the given name. Returns an error if the name is blank or already exists. 
    // By default, the new route will be made active, but this can be overridden with the `makeActive` parameter.
    addRoute = (routeName: string, makeActive = true): AddRouteError | void => {
        if(!routeName) return AddRouteError.BlankName;
        if(this.doesRouteWithNameExist(routeName)) return AddRouteError.DuplicateName;
        const newRoute: Route = {
            routeName,
            routeId: crypto.randomUUID()
        }
        this.updateState(state => ({...state, routes: [...state.routes, newRoute], openRouteIndex: makeActive ? state.routes.length : state.openRouteIndex}));
        if(makeActive) this.syncRouteVisibility(); // AI-generated: sync visibility after adding new active route, which may affect visibility if "All" was previously selected
        this.emitEvent({type: 'newRoute', route: newRoute});
    }

    // Removes the route with the given ID. Returns an error if no route with the given ID exists.
    // Note: Removing a route will also set the active route to null if the removed route was active, but will not change the active route if it wasn't.
    removeRoute = (routeId: string): RemoveRouteError | void => {
        const routeIndex = this.getState().routes.findIndex(r => r.routeId === routeId);
        if(routeIndex === -1) return RemoveRouteError.UnknownRoute;
        this.updateState(state => {
            const newRoutes = [...state.routes];
            newRoutes.splice(routeIndex, 1);
            AppState.MapData.removeMarkersByRouteId(routeId); 
            
            // openRouteIndex may change depending on the index of the removed route and the currently active route.
            return {...state, routes: newRoutes, openRouteIndex: state.openRouteIndex === routeIndex ? -1 : state.openRouteIndex > routeIndex ? state.openRouteIndex - 1 : state.openRouteIndex};
        });
        this.syncRouteVisibility(); // AI-generated: sync visibility after route removal, which may affect which route is visible if the active route was removed
        this.emitEvent({type: 'removeRoute', routeId});
    }

    // Sets whether the 'new route' dialog is open or closed.
    setNewRouteDialogOpen = (open: boolean) => {
        this.updateState(state => ({...state, newRouteDialogOpen: open}));
    }

    // Sets the active route to the route with the given ID. Passing "default" returns to "show everything".
    // Returns an error if no route with the given ID exists.
    setActiveRoute = (routeId: 'default' | string): SetActiveRouteError | void => {
        if(routeId === this.getActiveRouteId()) return;
        if(routeId === 'default') {
            this.updateState(state => ({...state, openRouteIndex: -1}));
            return this.syncRouteVisibility();
        }
        const routeIndex = this.getState().routes.findIndex(r => r.routeId === routeId);
        if(routeIndex === -1) return SetActiveRouteError.UnknownRoute;
        this.updateState(state => ({...state, openRouteIndex: routeIndex}));
        this.syncRouteVisibility(); // AI-generated: sync visibility after setting active route
    }

    toggleActiveRoute = (routeId: string): SetActiveRouteError | void => {
        const state = this.getState();
        const routeIndex = state.routes.findIndex(r => r.routeId === routeId);

        if (routeIndex === -1) {
            return SetActiveRouteError.UnknownRoute;
        }

        const isCurrentlyActive = state.openRouteIndex === routeIndex;

        this.updateState(currentState => ({
            ...currentState,
            openRouteIndex: isCurrentlyActive ? -1 : routeIndex,
        }));

        AppState.MapData.setRouteVisibility(
            routeId,
            !isCurrentlyActive
        );
    };

    // Sets the name of the route with the given ID. 
    // Returns an error if the new name is blank, if no route with the given ID exists, or if a route with the new name already exists.
    setRouteName = (routeId: string, newName: string): SetRouteNameError | void => {
        if(!newName) return SetRouteNameError.BlankName;
        if(this.doesRouteWithNameExist(newName)) return SetRouteNameError.DuplicateName;
        const routeIndex = this.getState().routes.findIndex(r => r.routeId === routeId);
        if(routeIndex === -1) return SetRouteNameError.UnknownRoute;
        this.updateState(state => {
            const newRoutes = [...state.routes];
            newRoutes[routeIndex] = {...newRoutes[routeIndex], routeName: newName};
            return {...state, routes: newRoutes};
        });
        this.emitEvent({type: 'routeNameChanged', routeId, newName});
    }

    focusMarker = (markerId: string) => {
        this.emitEvent({
            type: 'focusMarker',
            markerId
        });
    }

    // Helper command to pan the map to a given marker. Emits a 'focusMarker' event.
    panToMarker = (marker: MarkerData) => {
        AppState.MapData.goTo({
            lat: marker.lat,
            lon: marker.lon
        });

        this.focusMarker(marker.id);
    }

    // Initializer for the NavigationDataStore. Call during app startup.
    static initialize() {
        super.initialize(new NavigationDataStore());
    }
}

declare global {
    interface IAppState {
        readonly Navigation: NavigationDataStore;
    }
}