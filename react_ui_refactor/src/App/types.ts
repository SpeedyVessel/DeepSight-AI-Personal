import { UnsubscribeFunction } from "../Helpers";
import { FeatureClickedEvent, MarkerAddedEvent, MarkerRemovedEvent, ZoneClickedEvent } from "../Map";

export enum AppSidebar {
    Navigation,
    Chat
}

export interface AppSidebarVisibilityChangedEvent {
    type: 'appSidebarVisibilityChanged';
    sidebar: AppSidebar;
    visible: boolean;
}

export interface AppEvents {
    'appSidebarVisibilityChanged': AppSidebarVisibilityChangedEvent;
    'markerAdded': MarkerAddedEvent;
    'markerRemoved': MarkerRemovedEvent;
    'zoneClicked': ZoneClickedEvent;
    'featureClicked': FeatureClickedEvent;
}

export type CommandResult = boolean;

export interface AppSidebarCommandsBase {
    open(): CommandResult;
    close(): CommandResult;
}

export interface NavigationSidebarCommands extends AppSidebarCommandsBase {}
export interface ChatSidebarCommands extends AppSidebarCommandsBase {}

export type CommandHandler<T> = T & { register(implementation: T): void };

export interface IAppContext {
    readonly NavigationSidebar: CommandHandler<NavigationSidebarCommands>;
    readonly ChatSidebar: CommandHandler<ChatSidebarCommands>;

    on<EventType extends keyof AppEvents>(eventType: EventType, callback: (event: AppEvents[EventType]) => void): UnsubscribeFunction;
    off<EventType extends keyof AppEvents>(eventType: EventType, callback: (event: AppEvents[EventType]) => void): void;
    emit<EventType extends keyof AppEvents>(event: AppEvents[EventType]): void;
}