import { UnsubscribeFunction } from "../Helpers";
import { FeatureClickedEvent, LineAddedEvent, LineRemovedEvent, MarkerAddedEvent, MarkerRemovedEvent, ZoneClickedEvent } from "../Map";

export enum AppSidebar {
    Navigation,
    Chat
}

export interface AppEventBase<TType extends string = string> {
    type: TType;
}

// Sidebar visibility change event
export interface AppSidebarVisibilityChangedEvent extends AppEventBase<'appSidebarVisibilityChanged'> {
    sidebar: AppSidebar;
    visible: boolean;
}

// App event map, update as needed. Note that any event type needs to have a 'type' field for the EventBus to work properly
type AppEventsMap = {
    'appSidebarVisibilityChanged': AppSidebarVisibilityChangedEvent;
    'markerAdded': MarkerAddedEvent;
    'markerRemoved': MarkerRemovedEvent;
    'lineAdded': LineAddedEvent;
    'lineRemoved': LineRemovedEvent;
    'zoneClicked': ZoneClickedEvent;
    'featureClicked': FeatureClickedEvent;
};

export type AppEvents = {
    [K in keyof AppEventsMap]: AppEventsMap[K] extends AppEventBase<K> ? AppEventsMap[K] : never;
};

// Always true when a component handles the command. False means that there isn't a component that's set to handle the command.
export type CommandResult = boolean;

// Base interface for app sidebar commands (all app sidebars should implement these)
export interface AppSidebarCommandsBase {
    open(): CommandResult;
    close(): CommandResult;
}

export interface NavigationSidebarCommands extends AppSidebarCommandsBase {}
export interface ChatSidebarCommands extends AppSidebarCommandsBase {}

export type CommandHandler<T> = T & { register(implementation: T): UnsubscribeFunction }; // maybe change each function in T to return CommandResult so T's methods can just return void?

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
    coordinates: Array<[number, number]>;
    riskScore: number;
    reason?: string;
    owner?: string;
}

export interface LineData {
    id: string;
    markerIds: readonly string[];
}

export interface MapDataContextType {
    readonly markers: ReadonlyMap<string, MarkerData>;
    addMarker: (lat: number, lon: number, mgrsText?: string) => CommandResult;
    removeMarker: (id: string) => CommandResult;
    getMarker: (id: string) => Readonly<MarkerData> | undefined;
    getAllMarkers: () => readonly Readonly<MarkerData>[];
    clearMarkers: () => CommandResult;
    readonly zones: ReadonlyMap<string, ZoneData>;
    getZone: (id: string) => Readonly<ZoneData> | undefined;
    getAllZones: () => readonly Readonly<ZoneData>[];
    readonly lines: ReadonlyMap<string, LineData>;
    connectMarkers: (markerIds: readonly string[]) => CommandResult;
    clearLines: () => CommandResult;
    getLine: (id: string) => Readonly<LineData> | undefined;
    getAllLines: () => readonly Readonly<LineData>[];
}

export interface IAppContext {
    readonly NavigationSidebar: CommandHandler<NavigationSidebarCommands>;
    readonly ChatSidebar: CommandHandler<ChatSidebarCommands>;
    readonly MapData: CommandHandler<MapDataContextType>;

    // Add an event listener for the specified event type. Returns an unsubscribe function to remove the listener (use with useEffect or similar hook).
    on<EventType extends keyof AppEvents>(eventType: EventType, callback: (event: AppEvents[EventType]) => void): UnsubscribeFunction;
    off<EventType extends keyof AppEvents>(eventType: EventType, callback: (event: AppEvents[EventType]) => void): void;
    emit<EventType extends keyof AppEvents>(event: AppEvents[EventType]): void;
}
