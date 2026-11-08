// App-wide sidebar enum.
export enum AppSidebar {
    Navigation,
    Chat
}

// Base type for events.
export interface AppEventBase<TType extends string = string> {
    // The name of the event.
    readonly type: TType;
}

// Sidebar visibility change event
export interface AppSidebarVisibilityChangedEvent extends AppEventBase<'appSidebarVisibilityChanged'> {
    // The affected sidebar.
    readonly sidebar: AppSidebar;

    // Whether it's currently visible.
    readonly visible: boolean;
}

// Describes a single marker on the map.
// When creating, you can use the mgrs utilities to convert between lat/long <-> mgrs
// as needed.
export interface MarkerData {
    // The ID of the marker.
    readonly id: string;

    // The latitude of the marker.
    readonly lat: number;

    // The longitude of the marker.
    readonly lon: number;

    // The MGRS of the marker.
    readonly mgrs: string;

    // Time when the marker was created.
    readonly timestamp: number;

    // Owning route ID, or "default" if the marker doesn't belong to a route.
    readonly ownerRouteId: "default" | string;

    // The user-supplied name of the marker.
    readonly name?: string;

    // Whether the marker is hidden on the map.
    readonly hidden?: boolean;

    readonly piracyIncident?: any;

    readonly piracyIncidents?: any[];
}

// Describes a zone that's drawn on the map between coordinates.
export interface ZoneData {
    // The ID of the zone.
    readonly id: string;

    // The name of the zone.
    readonly name: string;

    // The coordinates of the zone.
    readonly coordinates: Array<[number, number]>;

    // The risk score of the zone.
    readonly riskScore: number;

    // Reason for the zone's existence.
    readonly reason?: string;

    // Owner of the zone.
    readonly owner?: string;

    // Whether the zone is hidden on the map.
    readonly hidden?: boolean;
}

// Describes a line that's drawn on the map between multiple markers.
export interface LineData {
    // The ID of the line.
    readonly id: string;

    // The markers that the line draws between.
    readonly markerIds: readonly string[];

    // Whether the line is hidden.
    readonly hidden?: boolean;
}

// Enum used in ChatMessages to describe the source of the message.
export enum ChatMessageSource {
    System,
    User
}

// Enum used in error events to describe the cause of the error.
export enum ChatFailure {
    ConnectionError,
    MissingMarker,
    UnknownChatId,
    RequestError
}

// Enum used in error events to describe the failing component.
export enum ChatFailureComponent {
    Chat,
    ChatMessage
}

// Represents a single message in a Chat.
export interface ChatMessage {
    // ID of this chat message
    readonly id: string;

    // ID of the Chat this message belongs to
    readonly chatId: string;

    // The date this message was generated at
    readonly date: number;

    // The contents of the message
    readonly data: string;

    // Source of the message (user or system); affects styling.
    readonly source: ChatMessageSource;

    // Whether the message should render as an error; affects styling.
    readonly isError?: boolean;
}

// Represents a single chat. Must be linked to either a marker or route.
export interface Chat {
    // ID of this chat
    readonly id: string;

    // Either marker or route ID
    readonly linkedId: string;

    // Creation date of this chat
    readonly startDate: number;

    // Whether the linkedId refers to a route or marker ID
    readonly isForRoute?: boolean;

    // The name of the chat; defaults to the grid coordinate of the marker or route name of the route
    readonly name: string;

    // The last time this chat was updated
    readonly lastDate: number;

    // The list of messages that belongs to this chat
    readonly messages: DeepReadonly<ChatMessage[]>;

    // If set, indicates that the chat is currently waiting for a response and the text to show while waiting.
    readonly loadingText?: string;

    // If set and not loading, shows a dot next to the chat.
    readonly unread?: boolean;
}

// Event dispatched when a new message is added to a chat.
export interface NewChatMessageEvent extends AppEventBase<"newChatMessage"> {
    // The added message.
    readonly message: ChatMessage;
}

// Event dispatched when any component wants the sidebar to show a particular Chat in a ChatView.
export interface RequestChatSidebarFocusChatEvent extends AppEventBase<"requestChatSidebarFocusChat"> {
    // The ID of the chat to show.
    readonly id: string;
}

// Event dispatched when a failure happens with a chat.
export interface ChatFailedEvent extends AppEventBase<"chatFailed"> {
    // The error message. 
    readonly errorMsg: string;

    // The cause of the error.
    readonly failure: ChatFailure;

    // The component type that the error pertains to (either Chat or ChatMessage).
    readonly source: ChatFailureComponent;
}

// Event dispatched when a new chat is added to the ChatList.
export interface NewChatEvent extends AppEventBase<"newChat"> {
    // The added chat.
    readonly chat: Chat;
}

// Event dispatched when a chat is removed from the ChatList.
export interface ChatRemovedEvent extends AppEventBase<"chatRemoved"> {
    // The removed chat.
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
