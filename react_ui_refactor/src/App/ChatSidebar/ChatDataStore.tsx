import { DataStoreBase, StateInterfaceBase } from "../DataStore";
import { AppSidebar, AppSidebarVisibilityChangedEvent, Chat, ChatMessage, ChatMessageSource, ChatRemovedEvent, MarkerData, NewChatEvent, NewChatMessageEvent } from "../types";

export interface ChatState extends StateInterfaceBase {
    sidebarOpen: boolean;
    chats: Chat[];
    chatIndex: number;
    isLoading: boolean;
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

export class ChatDataStore extends DataStoreBase<ChatState, ChatEventMap> {
    private constructor() {
        super({name: 'Chat', sidebarOpen: false, chats: [], chatIndex: -1, isLoading: false});
    }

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

    setLoading = (newLoading: boolean) => { // Note: newChatMessage may set isLoading without calling this function
        if(newLoading === this.getState().isLoading) return;
        this.updateState(state => ({...state, isLoading: newLoading}));
    }
    // todo use id instead of marker?
    newChat = (marker: MarkerData, switchToChat: boolean = true) => { // Note: Consumers expect this to never fail
        const newChat: Chat = {id: crypto.randomUUID(), startDate: Date.now(), lastDate: Date.now(), messages: [], markerId: marker.id, name: marker.name || marker.mgrs};
        const newIndex = switchToChat ? 0 : this.getState().chatIndex;
        this.updateState(state => ({...state, chatIndex: newIndex, chats: [newChat, ...state.chats]}));
        this.emitEvent({type: 'newChat', chat: newChat});
        if(switchToChat) this.openSidebar();
    }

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

    newChatMessage = (chatId: string, message: string, source: ChatMessageSource, renderAsError?: boolean) => {
        const chatIndex = this.getState().chats.findIndex(v => v.id === chatId);
        if(chatIndex === -1) {
            return {
                code: ChatErrorCode.ChatIdNotFound, 
                msg: `newChatMessage failed to add message '${message}' from source '${source}' because chat id '${chatId}' was not found!`
            } as ChatError
        }
        const chat = this.getState().chats[chatIndex];

        const newMessage: ChatMessage = {
            chatId: chatId,
            data: message,
            date: Date.now(),
            id: crypto.randomUUID(),
            source: source,
            isError: renderAsError
        }

        const newChat = {...chat, messages: [...chat.messages, newMessage] }
        const newChats = [...this.getState().chats];
        newChats[chatIndex] = newChat;
        this.updateState(state => ({...state, isLoading: source === ChatMessageSource.User, chats: [...newChats]}))
        this.emitEvent({type: 'newChatMessage', message: newMessage});

        if(source === ChatMessageSource.User) {
            return new Promise<ChatError | undefined>((resolve) => {
                const mgrs = AppState.MapData.getMarker(chat.markerId)?.mgrs; // this is a very, very rare case where one data store 'depends' on another. usually we want to avoid this, but since we're just using a getter it's fine. never mutate state from another store without extreme caution.
                if(!mgrs) return resolve({code: ChatErrorCode.MarkerIdNotFound, msg: `Failed to find marker for chat with id '${chatId}' and marker id '${chat.markerId}' when trying to send message to backend. This likely means the marker was deleted while the chat was open.`} as ChatError);
                Endpoint.analyze({grid: mgrs, query: message}).then(response => {
                    this.newChatMessage(chatId, response.summary, ChatMessageSource.System, false);
                    resolve(undefined);
                }, rejection => {
                    console.warn(rejection);
                    const stringifiedReject = rejection.toString?.() ?? JSON.stringify(rejection);
                    resolve({code: ChatErrorCode.NetworkError, msg: stringifiedReject});
                    this.newChatMessage(chatId, stringifiedReject, ChatMessageSource.System, true);
                }).finally(() => this.setLoading(false));
            });
        }
    }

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
        const newChatIndex =
            state.chatIndex === -1 ? -1 :
            index === state.chatIndex ? -1 :
            index < state.chatIndex ? state.chatIndex - 1 :
            state.chatIndex;
        this.updateState(state => ({...state, chatIndex: newChatIndex, chats: nextChats}));
        this.emitEvent({type: 'chatRemoved', chat: target});
    }

    focusChatInSidebar = (chatId: string) => { // Note: removeChat and newChat can set the chatIndex without calling this function
        const index = this.getState().chats.findIndex(v => v.id === chatId);
        if(index === -1) {
            return {
                code: ChatErrorCode.ChatIdNotFound,
                msg: `focusChatInSidebar failed to focus chat because chat id '${chatId}' was not found!`
            } as ChatError
        }
        this.updateState(state => ({...state, chatIndex: index}));
    }

    unfocusChatInSidebar = () => {
        if(this.getState().chatIndex === -1) return;
        this.updateState(state => ({...state, chatIndex: -1}));
    }

    getSidebarFocusedChat = () => {
        const state = this.getState();
        // AI-detected bug: stale or corrupted indices should not read past the chats array.
        if(state.chatIndex < 0 || state.chatIndex >= state.chats.length) return null;
        return state.chats[state.chatIndex] as Readonly<Chat>;
    }

    getChat = (chatId: string): Readonly<Chat> | null => {
        return this.getState().chats.find(v => v.id === chatId) ?? null;
    }

    getChatMessages = (chatId: string): ReadonlyArray<ChatMessage> | null => {
        return this.getChat(chatId)?.messages ?? null;
    }

    getChats = (): ReadonlyArray<Chat> => {
        return this.getState().chats;
    }

    getChatsForMarker = (marker: MarkerData): ReadonlyArray<Chat> => {
        return this.getChats().filter(v => v.markerId === marker.id);
    }

    static initialize() {
        super.initialize(new ChatDataStore());
    }
}

declare global {
    interface IAppState {
        readonly Chat: ChatDataStore;
    }
}
