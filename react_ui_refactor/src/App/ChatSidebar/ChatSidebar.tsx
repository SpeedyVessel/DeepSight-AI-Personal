import { useEffect, useState } from "react";
import { Sidebar, SidebarDirection } from "../../MiscElements";
import { useAppContext } from "../AppContext";
import { AppSidebar, Chat, ChatFailure, ChatFailureComponent, ChatMessage, ChatMessageSource } from "../types";
import Typography from "@mui/material/Typography";
import ChatList from "./ChatList";
import ChatView from "./ChatView";

let tested = false;

enum PendingEventType {
    AddChat,
    RemoveChat,
    AddMessage
}

interface PendingChatEvent {
    type: PendingEventType;
    data: object;
}

let PendingChatEvents: PendingChatEvent[] = [];

export default function ChatSidebar() {
    const [chatSidebarOpen, setChatSidebarOpen] = useState(false);
    const [chatIndex, setChatIndex] = useState(-1);
    const [chats, setChats] = useState<Chat[]>([]);
    const AppContext = useAppContext();

    /** TESTING **/

    setTimeout(() => {
        if(tested) return;
        tested = true;
        const id = crypto.randomUUID();
        AppContext.on('newChat', ev => {
            AppContext.ChatSidebar.newChatMessage(ev.chat.id, "This is roughly what an AI response would look like. It takes up the whole width, while user messages take up 75% of the width.", ChatMessageSource.System);
            //AppContext.ChatSidebar.unfocusChatInSidebar();
        })
        AppContext.ChatSidebar.newChat({id, lat: 5, lon: 5, timestamp: Date.now(), mgrs: '18S UJ 23485 06471'})
        AppContext.ChatSidebar.newChat({id, lat: 5, lon: 5, timestamp: Date.now(), mgrs: '18S UJ 23485 06472'})
    }, 5000);

    /*************/

    // Emits a visibility change event whenever the chatSidebarOpen state changes
    useEffect(() => 
        AppContext.emit({type: 'appSidebarVisibilityChanged', sidebar: AppSidebar.Chat, visible: chatSidebarOpen}), 
    [chatSidebarOpen, AppContext]);

    // Registers the command handlers
    useEffect(() => {
        return AppContext.ChatSidebar.register({
            openSidebar: () => {
                setChatSidebarOpen(true);
                return true;
            },
            closeSidebar: () => {
                setChatSidebarOpen(false);
                return true;
            },
            getChat: (id) => {
                return chats.find(v => v.id === id) ?? null;
            },
            getChatMessages: (chatId) => {
                return chats.find(v => v.id === chatId)?.messages ?? null;
            },
            getChats: () => {
                return chats;
            },
            getChatsForMarker: (marker) => {
                return chats.filter(v => v.marker.id === marker.id);
            },
            newChat: (marker) => {
                const newChat: Chat = {id: crypto.randomUUID(), startDate: Date.now(), lastDate: Date.now(), messages: [], marker: marker};
                // todo we might need to make a network request here during final integration, once the mechanisms behind chat storage/instantiation is made
                PendingChatEvents.push({type: PendingEventType.AddChat, data: newChat});
                setChats([newChat, ...chats]);
                setChatIndex(0);
                return true;
            },
            newChatMessage: (chatId, message, source) => {
                const chat = chats.find(v => v.id === chatId);
                if(!chat) {
                    const msg = `Failed to add message "${message}" with source ${source} and chat ID ${chatId}: Chat with ID not found!`;
                    AppContext.emit({type: 'chatFailed', source: ChatFailureComponent.Chat, failure: ChatFailure.UnknownChatId, errorMsg: msg});
                    console.log(msg);
                    return true;
                }

                const newMessage: ChatMessage = {
                    chatId: chatId,
                    data: message,
                    date: Date.now(),
                    id: crypto.randomUUID(),
                    source: source
                }

                // todo again, once the network request shape is worked out, we would do that here and emit in the callback
                // it's also possible that we would just forward the arguments and get the message shape back as a json

                // @ts-ignore For some reason, the ide doesn't recognize that I already null checked 'chat'
                chat.messages = [...chat.messages, newMessage]
                PendingChatEvents.push({type: PendingEventType.AddMessage, data: newMessage});
                setChats([...chats]);
                return true;
            },
            focusChatInSidebar: (chatId) => {
                const index = chats.findIndex(v => v.id === chatId);
                if(index === -1) {
                    const msg = `Failed to focus chat with chat ID ${chatId}: Chat with ID not found!`;
                    AppContext.emit({type: 'chatFailed', source: ChatFailureComponent.Chat, failure: ChatFailure.UnknownChatId, errorMsg: msg})
                    console.log(msg);
                    return true;
                }
                setChatIndex(index);
                return true;
            },
            removeChat: (chatId) => {
                const chat = chats.find(v => v.id === chatId);
                if(!chat) {
                    const msg = `Failed to remove chat with chat ID ${chatId}: Chat with ID not found!`;
                    AppContext.emit({type: 'chatFailed', source: ChatFailureComponent.Chat, failure: ChatFailure.UnknownChatId, errorMsg: msg})
                    console.log(msg);
                    return true;
                }

                PendingChatEvents.push({type: PendingEventType.RemoveChat, data: chat})
                setChats(oldChats => oldChats.filter(v => v !== chat));
                return true;
            },
            unfocusChatInSidebar: () => {
                setChatIndex(-1);
                return true;
            }
        });
    }, [AppContext, chats, chatIndex]);

    useEffect(() => {
        PendingChatEvents.forEach(event => {
            switch(event.type) {
                case PendingEventType.AddChat: return AppContext.emit({type: 'newChat', chat: event.data as Chat})
                case PendingEventType.RemoveChat: return AppContext.emit({type: 'chatRemoved', chat: event.data as Chat})
                case PendingEventType.AddMessage: return AppContext.emit({type: 'newChatMessage', message: event.data as ChatMessage})
            }
        });
        PendingChatEvents = [];
    }, [chats, AppContext])

    return (
        <Sidebar open={chatSidebarOpen} 
                 onCloseRequested={() => setChatSidebarOpen(false)} 
                 title="Chat" from={SidebarDirection.Right} 
                 sx={{backgroundColor: 'lightblue', maxWidth: '300px'}}>
            {chatIndex === -1 ? 
                <ChatList onDeleteRequested={AppContext.ChatSidebar.removeChat} 
                        onNavigateRequested={AppContext.ChatSidebar.focusChatInSidebar} 
                        chats={chats} />
                : <ChatView chat={chats[chatIndex]} 
                            onSendMessage={(msg) => AppContext.ChatSidebar.newChatMessage(chats[chatIndex]?.id, msg, ChatMessageSource.User)}/>}
        </Sidebar>
    )
}