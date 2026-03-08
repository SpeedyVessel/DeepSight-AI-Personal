import { UnsubscribeFunction } from "../Helpers";
import { FeatureClickedEvent, MarkerAddedEvent, MarkerRemovedEvent, ZoneClickedEvent } from "../Map";

export enum AppSidebar {
    Navigation,
    Chat
}

// Sidebar visibility change event
export interface AppSidebarVisibilityChangedEvent {
    type: 'appSidebarVisibilityChanged';
    sidebar: AppSidebar;
    visible: boolean;
}

// App event map, update as needed. Note that any event type needs to have a 'type' field for the EventBus to work properly
// TODO make all events extend a base interface that includes the 'type' field, to enforce this at the type level
export interface AppEvents {
    'appSidebarVisibilityChanged': AppSidebarVisibilityChangedEvent;
    'markerAdded': MarkerAddedEvent;
    'markerRemoved': MarkerRemovedEvent;
    'zoneClicked': ZoneClickedEvent;
    'featureClicked': FeatureClickedEvent;
}

// Always true when a component handles the command. False means that there isn't a component that's set to handle the command.
export type CommandResult = boolean;

// Base interface for app sidebar commands (all app sidebars should implement these)
export interface AppSidebarCommandsBase {
    open(): CommandResult;
    close(): CommandResult;
}

export interface NavigationSidebarCommands extends AppSidebarCommandsBase {}
export interface ChatSidebarCommands extends AppSidebarCommandsBase {}

export type CommandHandler<T> = T & { register(implementation: T): void }; // TODO maybe change each function in T to return CommandResult so T's methods can just return void

export interface IAppContext {
    readonly NavigationSidebar: CommandHandler<NavigationSidebarCommands>;
    readonly ChatSidebar: CommandHandler<ChatSidebarCommands>;

    // Add an event listener for the specified event type. Returns an unsubscribe function to remove the listener (use with useEffect or similar hook).
    on<EventType extends keyof AppEvents>(eventType: EventType, callback: (event: AppEvents[EventType]) => void): UnsubscribeFunction;
    off<EventType extends keyof AppEvents>(eventType: EventType, callback: (event: AppEvents[EventType]) => void): void;
    emit<EventType extends keyof AppEvents>(event: AppEvents[EventType]): void;
}