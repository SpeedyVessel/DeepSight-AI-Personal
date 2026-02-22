import { FeatureClickedEvent, MarkerAddedEvent, MarkerRemovedEvent, ZoneClickedEvent } from "../Map";

export enum AppSidebar {
    Navigation,
    Chat
}

export interface AppSidebarVisibilityChangedEvent {
    type: 'sidebarVisibilityChanged';
    sidebar: AppSidebar;
    visible: boolean;
}

export interface AppEvents {
    'sidebarVisibilityChanged': AppSidebarVisibilityChangedEvent;
    'markerAdded': MarkerAddedEvent;
    'markerRemoved': MarkerRemovedEvent;
    'zoneClicked': ZoneClickedEvent;
    'featureClicked': FeatureClickedEvent;
}

export type CommandResult = boolean;

export interface SidebarCommandsBase {
    open(): CommandResult;
    close(): CommandResult;
}

export interface NavigationSidebarCommands extends SidebarCommandsBase {}
export interface ChatSidebarCommands extends SidebarCommandsBase {}

export type CommandHandler<T> = T & { register(implementation: T): void };

export interface AppApi {
    NavigationSidebar: CommandHandler<NavigationSidebarCommands>;
    ChatSidebar: CommandHandler<ChatSidebarCommands>;

    on<EventType extends keyof AppEvents>(eventType: EventType, callback: (event: AppEvents[EventType]) => void): void;
    off<EventType extends keyof AppEvents>(eventType: EventType, callback: (event: AppEvents[EventType]) => void): void;
    emit<EventType extends keyof AppEvents>(event: AppEvents[EventType]): void;
}