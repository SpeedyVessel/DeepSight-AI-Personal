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
export type AppEventsMap = {
    'appSidebarVisibilityChanged': AppSidebarVisibilityChangedEvent;
    'markerAdded': MarkerAddedEvent;
    'markerRemoved': MarkerRemovedEvent;
    'lineAdded': LineAddedEvent;
    'lineRemoved': LineRemovedEvent;
    'zoneClicked': ZoneClickedEvent;
    'featureClicked': FeatureClickedEvent;
    'newChatMessage': NewChatMessageEvent;
    'newChat': NewChatEvent;
    'chatFailed': ChatFailedEvent;
    'chatRemoved': ChatRemovedEvent;
};

export type AppEvents = {
    [K in keyof AppEventsMap]: AppEventsMap[K] extends AppEventBase<K> ? AppEventsMap[K] : never;
};

// Always true when a component handles the command. False means that there isn't a component that's set to handle the command.
export type CommandResult = boolean;

// Base interface for app sidebar commands (all app sidebars should implement these)
export interface AppSidebarCommandsBase {
    openSidebar(): CommandResult;
    closeSidebar(): CommandResult;
}

export interface NavigationCommands extends AppSidebarCommandsBase {}
export interface ChatCommands extends AppSidebarCommandsBase {
    newChat(marker: MarkerData): CommandResult;
    newChatMessage(chatId: string, message: string, source: ChatMessageSource, error?: boolean): CommandResult;
    getChat(chatId: string): Readonly<Chat> | null;
    getChatMessages(chatId: string): ReadonlyArray<ChatMessage> | null;
    getChats(): ReadonlyArray<Chat>;
    getChatsForMarker(marker: MarkerData): ReadonlyArray<Chat> | null;
    focusChatInSidebar(chatId: string): CommandResult;
    unfocusChatInSidebar(): CommandResult;
    removeChat(chatId: string): CommandResult;
}

export type CommandHandler<T> = T & { register(implementation: T): UnsubscribeFunction }; // maybe change each function in T to return CommandResult so T's methods can just return void?

export interface MarkerData {
    id: string;
    lat: number;
    lon: number;
    mgrs: string;
    timestamp: number;
    ownerRouteId: string;
    name?: string;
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

export enum ChatMessageSource {
    System,
    User
}

export enum ChatFailure {
    ConnectionError,
    MissingMarker,
    UnknownChatId,
    RequestError
}

export enum ChatFailureComponent {
    Chat,
    ChatMessage
}

export interface ChatMessage {
    readonly id: string;
    readonly chatId: string;
    readonly date: number;
    readonly data: string;
    readonly source: ChatMessageSource;
    readonly isError?: boolean;
}

export interface Chat {
    readonly id: string;
    readonly linkedId: string; // either marker or route id
    readonly startDate: number;
    readonly isForRoute?: boolean;
    name: string;
    lastDate: number;
    messages: ChatMessage[]; // potential optimization: use a treemap keyed by date
    loadingText?: string; // If set, indicates that the chat is currently waiting for a response and the text to show while waiting. 
    unread?: boolean;
}

export interface NewChatMessageEvent extends AppEventBase<"newChatMessage"> {
    readonly message: ChatMessage;
}

export interface ChatFailedEvent extends AppEventBase<"chatFailed"> {
    readonly errorMsg: string;
    readonly failure: ChatFailure;
    readonly source: ChatFailureComponent;
}

export interface NewChatEvent extends AppEventBase<"newChat"> {
    readonly chat: Chat;
}

export interface ChatRemovedEvent extends AppEventBase<"chatRemoved"> {
    readonly chat: Chat;
}

export interface IAppContext {
    readonly NavigationSidebar: CommandHandler<NavigationCommands>;
    readonly ChatSidebar: CommandHandler<ChatCommands>;
    readonly MapData: CommandHandler<MapDataContextType>;

    // Add an event listener for the specified event type. Returns an unsubscribe function to remove the listener (use with useEffect or similar hook).
    on<EventType extends keyof AppEvents>(eventType: EventType, callback: (event: AppEvents[EventType]) => void): UnsubscribeFunction;
    off<EventType extends keyof AppEvents>(eventType: EventType, callback: (event: AppEvents[EventType]) => void): void;
    emit<EventType extends keyof AppEvents>(event: AppEvents[EventType]): void;
}

// From Gemini, better version of Readonly that works recursively.
export type DeepReadonly<T> = T extends (infer R)[]
  ? ReadonlyArray<DeepReadonly<R>> // Handle arrays
  : T extends Function
  ? T // Keep functions as is
  : T extends object
  ? { readonly [P in keyof T]: DeepReadonly<T[P]> } // Handle objects recursively
  : T; // Handle primitives