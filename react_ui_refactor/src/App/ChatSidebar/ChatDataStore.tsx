import { DataStoreBase, StateInterfaceBase } from "../DataStore";
import { AppSidebar, AppSidebarVisibilityChangedEvent, Chat, ChatMessage, ChatMessageSource, ChatRemovedEvent, MarkerData, NewChatEvent, NewChatMessageEvent } from "../types";

export interface ChatState extends StateInterfaceBase {
    sidebarOpen: boolean;
    chats: Chat[];
    chatIndex: number;
}

export interface ChatEventMap {
    'appSidebarVisibilityChanged': AppSidebarVisibilityChangedEvent;
    'newChat': NewChatEvent;
    'newChatMessage': NewChatMessageEvent;
    'chatRemoved': ChatRemovedEvent;
}

export enum ChatErrorCode {
    ChatIdNotFound,
    MarkerIdNotFound,
    NetworkError
}

export interface ChatError {
    readonly msg: string;
    readonly code: ChatErrorCode;
}

export function IsChatError(obj: any): obj is ChatError {
    return typeof obj['msg'] === 'string';
}

// Data store for the chat sidebar. 
// Holds the state of the chat sidebar, including the list of chats and their messages, and provides functions for manipulating that state.
export class ChatDataStore extends DataStoreBase<ChatState, ChatEventMap> {
    private constructor() {
        super({name: 'Chat', sidebarOpen: false, chats: [], chatIndex: -1});
    }

    // Sidebar open/close commands and getters
    openSidebar = () => {
        if(this.getState().sidebarOpen) return;
        this.updateState(state => ({...state, sidebarOpen: true}));
        this.emitEvent({type: 'appSidebarVisibilityChanged', sidebar: AppSidebar.Chat, visible: true});
    }

    closeSidebar = () => {
        if(!this.getState().sidebarOpen) return;
        this.updateState(state => ({...state, sidebarOpen: false}));
        this.emitEvent({type: 'appSidebarVisibilityChanged', sidebar: AppSidebar.Chat, visible: false});
    }

    isSidebarOpen = (): boolean => { return this.getState().sidebarOpen; }

    // Sets whether to show the loading text in the chat sidebar.
    // Uses `chat` state variable.
    setLoading = (chatId: string, newLoadingText: string | undefined) => { // Note: newChatMessage may set isLoading without calling this function
        if(newLoadingText === this.getState().chats.find(v => v.id === chatId)?.loadingText) return;
        const chatIndex = this.getState().chats.findIndex(v => v.id === chatId);
        if(chatIndex === -1) {
            console.warn(`setLoading failed to set loading state to '${newLoadingText}' because chat id '${chatId}' was not found!`);
            return;
        }
        const chat = this.getState().chats[chatIndex];
        const newChat = {...chat, loadingText: newLoadingText };
        const newChats = [...this.getState().chats];
        newChats[chatIndex] = newChat;
        this.updateState(state => ({...state, chats: [...newChats]}))
    }

    // Command to create a new chat associated with a given marker. Optionally can switch to the new chat in the sidebar immediately.
    // todo use id instead of marker?
    newChat = (marker: MarkerData, switchToChat: boolean = true) => { // Note: Consumers expect this to never fail
        const newChat: Chat = {id: crypto.randomUUID(), startDate: Date.now(), lastDate: Date.now(), messages: [], markerId: marker.id, name: marker.name || marker.mgrs};
        const newIndex = switchToChat ? 0 : this.getState().chatIndex;
        this.updateState(state => ({...state, chatIndex: newIndex, chats: [newChat, ...state.chats]}));
        this.emitEvent({type: 'newChat', chat: newChat});
        if(switchToChat) this.openSidebar();
    }

    // Command to set the name of a chat. Returns an error if no chat with the given ID exists or if the new name is invalid.
    setChatName = (chatId: string, newName: string): ChatError | undefined => {
        const chatIndex = this.getState().chats.findIndex(v => v.id === chatId);
        if(chatIndex === -1) {
            return {
                code: ChatErrorCode.ChatIdNotFound, 
                msg: `setChatName failed to set chat name to '${newName}' because chat id '${chatId}' was not found!`
            } as ChatError
        }
        const chat = this.getState().chats[chatIndex];
        const newChat = {...chat, name: newName }
        const newChats = [...this.getState().chats];
        newChats[chatIndex] = newChat;
        this.updateState(state => ({...state, chats: [...newChats]}))
    }

    // Command to add a new message to a chat. 
    // If the message is from the user, this will also send the message to the backend and add the response as a new system message. 
    // Returns an error if no chat with the given ID exists or if there was an error sending the message to the backend.
    newChatMessage = (chatId: string, message: string, source: ChatMessageSource, renderAsError?: boolean, loadingText = "Loading...") => {
        const idIndex = this.getState().chats.findIndex(v => v.id === chatId);
        if(idIndex === -1) {
            return {
                code: ChatErrorCode.ChatIdNotFound, 
                msg: `newChatMessage failed to add message '${message}' from source '${source}' because chat id '${chatId}' was not found!`
            } as ChatError
        }
        const chat = this.getState().chats[idIndex];

        const newMessage: ChatMessage = {
            chatId: chatId,
            data: message,
            date: Date.now(),
            id: crypto.randomUUID(),
            source: source,
            isError: renderAsError
        }

        const newChat = {...chat, messages: [...chat.messages, newMessage], loadingText: source === ChatMessageSource.User ? loadingText : undefined};
        const newChats = [...this.getState().chats];
        newChats[idIndex] = newChat;
        this.updateState(state => ({...state, chats: [...newChats]}))
        this.emitEvent({type: 'newChatMessage', message: newMessage});

        if(source === ChatMessageSource.User) {
            return new Promise<ChatError | undefined>((resolve) => {
                const marker = AppState.MapData.getMarker(chat.markerId); // this is a very, very rare case where one data store 'depends' on another. usually we want to avoid this, but since we're just using a getter it's fine. never mutate state from another store without extreme caution.
                const mgrs = marker?.mgrs; 
                if(!mgrs) {
                    //AI fix: clear per-chat loading when the backend request cannot start.
                    this.setLoading(chatId, undefined);
                    return resolve({code: ChatErrorCode.MarkerIdNotFound, msg: `Failed to find marker for chat with id '${chatId}' and marker id '${chat.markerId}' when trying to send message to backend. This likely means the marker was deleted while the chat was open.`} as ChatError);
                }
                Endpoint.analyze({grid: mgrs, query: message, marker_name: marker?.name}).then(response => {
                    this.newChatMessage(chatId, response.summary, ChatMessageSource.System, false);
                    resolve(undefined);
                }, rejection => {
                    console.warn(rejection);
                    const stringifiedReject = rejection.toString?.() ?? JSON.stringify(rejection);
                    resolve({code: ChatErrorCode.NetworkError, msg: stringifiedReject});
                    this.newChatMessage(chatId, stringifiedReject, ChatMessageSource.System, true);
                }).finally(() => {
                    this.setLoading(chatId, undefined);
                    //AI fix: re-resolve the chat index after async completion so chat list mutations do not target the wrong item.
                    const state = this.getState();
                    const currentChatIndex = state.chats.findIndex(v => v.id === chatId);
                    const focusedChatId = state.chatIndex >= 0 && state.chatIndex < state.chats.length ? state.chats[state.chatIndex].id : undefined;
                    if(currentChatIndex !== -1 && focusedChatId !== chatId) {
                        const chat = state.chats[currentChatIndex];
                        if(chat) {
                            const newChat = {...chat, unread: true};
                            const newChats = [...state.chats];
                            newChats[currentChatIndex] = newChat;
                            this.updateState(state => ({...state, chats: [...newChats]}))
                        }
                    }
                });
            });
        }
    }

    // Command to remove a chat with the given ID. Returns an error if no chat with the given ID exists.
    removeChat = (chatId: string) => {
        const state = this.getState();
        const index = state.chats.findIndex(v => v.id === chatId);
        if(index === -1) {
            return {
                code: ChatErrorCode.ChatIdNotFound, 
                msg: `removeChat failed to remove chat because chat id '${chatId}' was not found!`
            } as ChatError
        }
        const target = state.chats[index];
        const nextChats = state.chats.filter(v => v !== target);
        // AI-detected bugfix: fix index shifting
        const newChatIndex =
            state.chatIndex === -1 ? -1 :
            index === state.chatIndex ? -1 :
            index < state.chatIndex ? state.chatIndex - 1 :
            state.chatIndex;
        this.updateState(state => ({...state, chatIndex: newChatIndex, chats: nextChats}));
        this.emitEvent({type: 'chatRemoved', chat: target});
    }

    // Commands to focus/unfocus a chat in the sidebar, and getters to get the currently focused chat and its messages.
    focusChatInSidebar = (chatId: string) => { // Note: removeChat and newChat can set the chatIndex without calling this function
        const chats = this.getState().chats;
        const index = chats.findIndex(v => v.id === chatId);
        if(index === -1) {
            return {
                code: ChatErrorCode.ChatIdNotFound,
                msg: `focusChatInSidebar failed to focus chat because chat id '${chatId}' was not found!`
            } as ChatError
        }
        const chat = chats[index];
        const newChat = {...chat, unread: false};
        const newChats = [...chats];
        newChats[index] = newChat;
        this.updateState(state => ({...state, chatIndex: index, chats: newChats}));
    }

    // Unfocuses the current chat (if any), which navigates back to the ChatList in the sidebar.
    unfocusChatInSidebar = () => {
        if(this.getState().chatIndex === -1) return;
        this.updateState(state => ({...state, chatIndex: -1}));
    }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variables 'chatIndex' and 'chats'.)
    // Get the currently focused chat in the sidebar, or null if no chat is focused. 
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components should 
    // use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getSidebarFocusedChat = () => {
        const state = this.getState();
        // AI-detected bug: stale or corrupted indices should not read past the chats array.
        if(state.chatIndex < 0 || state.chatIndex >= state.chats.length) return null;
        return state.chats[state.chatIndex] as Readonly<Chat>;
    }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variable 'chats'.)
    // Get a chat by its ID. Returns null if no chat with the given ID exists. 
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components should 
    // use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getChat = (chatId: string): Readonly<Chat> | null => {
        return this.getState().chats.find(v => v.id === chatId) ?? null;
    }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variable 'chats'.)
    // Get the messages for a chat by the chat's ID. Returns null if no chat with the given ID exists. 
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components should 
    // use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getChatMessages = (chatId: string): ReadonlyArray<ChatMessage> | null => {
        return this.getChat(chatId)?.messages ?? null;
    }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variable 'chats'.)
    // Get the list of all chats. 
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that 
    // React components should use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getChats = (): ReadonlyArray<Chat> => {
        return this.getState().chats;
    }

    // (CAUTION- DO NOT USE IN EFFECTS WITHOUT CONSIDERATION. See `DataStoreBase` documentation. Uses state variable 'chats'.)
    // Get the list of chats associated with a given marker. 
    // Remember that the returned object should be treated as immutable (create new objects for any changes) and that React components should 
    // use `useDataStoreValue` for reactive updates instead of calling this function directly.
    getChatsForMarker = (marker: MarkerData): ReadonlyArray<Chat> => {
        return this.getChats().filter(v => v.markerId === marker.id);
    }

    // Initializer for the ChatDataStore. Call during app startup.
    static initialize() {
        super.initialize(new ChatDataStore());
    }
}

declare global {
    interface IAppState {
        readonly Chat: ChatDataStore;
    }
}
