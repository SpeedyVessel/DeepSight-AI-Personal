import { useEffect, useState } from "react";
import { Sidebar, SidebarDirection } from "../../MiscElements";
import { useAppContext } from "../AppContext";
import { AppSidebar, Chat, ChatFailure, ChatFailureComponent, ChatMessage, ChatMessageSource } from "../types";
import Typography from "@mui/material/Typography";
import ChatList from "./ChatList";
import ChatView from "./ChatView";

export default function ChatSidebar() {
    const [chatSidebarOpen, setChatSidebarOpen] = useState(false);
    const [chatIndex, setChatIndex] = useState(-1);
    const [chats, setChats] = useState<Chat[]>([]);
    const AppContext = useAppContext();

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
                setChats([newChat, ...chats]);
                setChatIndex(0);
                // todo we might need to make a network request here during final integration, once the mechanisms behind chat storage/instantiation is made
                AppContext.emit({type: "newChat", chat: newChat});
                return true;
            },
            newChatMessage: (chatId, message, source) => {
                const chat = chats.find(v => v.id === chatId);
                if(!chat) {
                    const msg = `Failed to add message "${message}" with source ${source} and chat ID ${chatId}: Chat with ID not found!`;
                    AppContext.emit({type: 'chatFailed', source: ChatFailureComponent.Chat, failure: ChatFailure.UnknownChatId, errorMsg: msg})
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
                chat.messages = [newMessage, ...chat.messages]
                setChats([...chats]);
                AppContext.emit({type: 'newChatMessage', message: newMessage});
                return true;
            },
            focusChatInSidebar: (chatId) => {
                const index = chats.findIndex(v => v.id === chatId);
                if(index === -1) {
                    const msg = `Failed to focus chat with chat ID ${chatId}: Chat with ID not found!`;
                    AppContext.emit({type: 'chatFailed', source: ChatFailureComponent.Chat, failure: ChatFailure.UnknownChatId, errorMsg: msg})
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
                    return true;
                }
                setChats(oldChats => oldChats.filter(v => v !== chat));
                AppContext.emit({type: 'chatRemoved', chat: chat});
                return true;
            }
        });
    }, [AppContext, chats, chatIndex]);

    return (
        <Sidebar open={chatSidebarOpen} 
                 onCloseRequested={() => setChatSidebarOpen(false)} 
                 title="Chat" from={SidebarDirection.Right} 
                 sx={{backgroundColor: 'lightblue', minWidth: '300px'}}>
            {chatIndex === -1 ? 
                <ChatList onDeleteRequested={AppContext.ChatSidebar.removeChat} 
                        onNavigateRequested={AppContext.ChatSidebar.focusChatInSidebar} 
                        chats={chats} />
                : <ChatView chat={chats[chatIndex]} 
                            onSendMessage={(msg) => AppContext.ChatSidebar.newChatMessage(chats[chatIndex].id, msg, ChatMessageSource.User)}/>}
        </Sidebar>
    )
}