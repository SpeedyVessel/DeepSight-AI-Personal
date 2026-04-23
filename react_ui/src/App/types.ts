// App-wide sidebar enum.
export enum AppSidebar {
    Navigation,
    Chat
}

// Base type for events.
export interface AppEventBase<TType extends string = string> {
    readonly type: TType; // The name of the event.
}

// Sidebar visibility change event
export interface AppSidebarVisibilityChangedEvent extends AppEventBase<'appSidebarVisibilityChanged'> {
    readonly sidebar: AppSidebar; // The affected sidebar.
    readonly visible: boolean; // Whether it's currently visible.
}

// Describes a single marker on the map.
// When creating, you can use the mgrs utilities to convert between lat/long <-> mgrs
// as needed.
export interface MarkerData {
    readonly id: string; // The ID of the marker.
    readonly lat: number; // The latitude of the marker.
    readonly lon: number; // The longitude of the marker.
    readonly mgrs: string; // The MGRS of the marker.
    readonly timestamp: number; // Time when the marker was created.
    readonly ownerRouteId: "default" | string; // Owning route ID, or "default" if the marker doesn't belong to a route.
    readonly name?: string; // The user-supplied name of the marker.
    readonly hidden?: boolean; // Whether the marker is hidden on the map.
}

// Describes a zone that's drawn on the map between coordinates.
export interface ZoneData {
    readonly id: string; // The ID of the zone.
    readonly name: string; // The name of the zone.
    readonly coordinates: Array<[number, number]>; // The coordinates of the zone.
    readonly riskScore: number; // The risk score of the zone.
    readonly reason?: string; // Reason for the zone's existence.
    readonly owner?: string; // Owner of the zone.
}

// Describes a line that's drawn on the map between multiple markers.
export interface LineData {
    readonly id: string; // The ID of the line.
    readonly markerIds: readonly string[]; // The markers that the line draws between.
    readonly hidden?: boolean; // Whether the line is hidden.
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
    readonly id: string; // ID of this chat message
    readonly chatId: string; // ID of the Chat this message belongs to
    readonly date: number; // The date this message was generated at
    readonly data: string; // The contents of the message
    readonly source: ChatMessageSource; // Source of the message (user or system); affects styling.
    readonly isError?: boolean; // Whether the message should render as an error; affects styling.
}

// Represents a single chat. Must be linked to either a marker or route.
export interface Chat {
    readonly id: string; // ID of this chat
    readonly linkedId: string; // either marker or route ID
    readonly startDate: number; // creation date of this chat
    readonly isForRoute?: boolean; // whether the linkedId refers to a route or marker ID
    readonly name: string; // the name of the chat; defaults to the grid coordinate of the marker or route name of the route
    readonly lastDate: number; // the last time this chat was updated
    readonly messages: DeepReadonly<ChatMessage[]>; // the list of messages that belongs to this chat
    readonly loadingText?: string; // If set, indicates that the chat is currently waiting for a response and the text to show while waiting. 
    readonly unread?: boolean; // If set and not loading, shows a dot next to the chat.
}

// Event dispatched when a new message is added to a chat.
export interface NewChatMessageEvent extends AppEventBase<"newChatMessage"> {
    readonly message: ChatMessage; // The added message.
}

// Event dispatched when any component wants the sidebar to show a particular Chat in a ChatView.
export interface RequestChatSidebarFocusChatEvent extends AppEventBase<"requestChatSidebarFocusChat"> {
    readonly id: string; // The ID of the chat to show.
}

// Event dispatched when a failure happens with a chat.
export interface ChatFailedEvent extends AppEventBase<"chatFailed"> {
    readonly errorMsg: string; // The error message. 
    readonly failure: ChatFailure; // The cause of the error.
    readonly source: ChatFailureComponent; // The component type that the error pertains to (either Chat or ChatMessage).
}

// Event dispatched when a new chat is added to the ChatList.
export interface NewChatEvent extends AppEventBase<"newChat"> {
    readonly chat: Chat; // The added chat.
}

// Event dispatched when a chat is removed from the ChatList.
export interface ChatRemovedEvent extends AppEventBase<"chatRemoved"> {
    readonly chat: Chat; // The removed chat.
}

// From Gemini, better version of Readonly that works recursively.
export type DeepReadonly<T> = T extends (infer R)[]
  ? ReadonlyArray<DeepReadonly<R>> // Handle arrays
  : T extends Function
  ? T // Keep functions as is
  : T extends object
  ? { readonly [P in keyof T]: DeepReadonly<T[P]> } // Handle objects recursively
  : T; // Handle primitives
