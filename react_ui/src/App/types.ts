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

export interface MarkerData {
    id: string;
    lat: number;
    lon: number;
    mgrs: string;
    timestamp: number;
    ownerRouteId: "default" | string;
    name?: string;
    hidden?: boolean;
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
    hidden?: boolean;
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

// Represents a single chat. Must be linked to either a marker or route.
export interface Chat {
    readonly id: string; // ID of this chat
    readonly linkedId: string; // either marker or route ID
    readonly startDate: number; // creation date of this chat
    readonly isForRoute?: boolean; // whether the linkedId refers to a route or marker ID
    readonly name: string; // the name of the chat; defaults to the grid coordinate of the marker or route name of the route
    readonly lastDate: number; // the last time this chat was updated
    readonly messages: ChatMessage[]; // the list of messages that belongs to this chat
    readonly loadingText?: string; // If set, indicates that the chat is currently waiting for a response and the text to show while waiting. 
    readonly unread?: boolean; // If set and not loading, shows a dot next to the chat.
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

// From Gemini, better version of Readonly that works recursively.
export type DeepReadonly<T> = T extends (infer R)[]
  ? ReadonlyArray<DeepReadonly<R>> // Handle arrays
  : T extends Function
  ? T // Keep functions as is
  : T extends object
  ? { readonly [P in keyof T]: DeepReadonly<T[P]> } // Handle objects recursively
  : T; // Handle primitives
