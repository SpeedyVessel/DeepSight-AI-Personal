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

// From Gemini, better version of Readonly that works recursively.
export type DeepReadonly<T> = T extends (infer R)[]
  ? ReadonlyArray<DeepReadonly<R>> // Handle arrays
  : T extends Function
  ? T // Keep functions as is
  : T extends object
  ? { readonly [P in keyof T]: DeepReadonly<T[P]> } // Handle objects recursively
  : T; // Handle primitives
