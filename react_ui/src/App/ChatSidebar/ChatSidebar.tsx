import { useEffect, useMemo, useState } from "react";
import { Sidebar, SidebarDirection } from "../../MiscElements";
import Typography from "@mui/material/Typography";
import ChatList from "./ChatList";
import ChatView from "./ChatView";
import { useDataStoreValue } from "../DataStore";
import ChatTitle from "./ChatTitle";

// Component that holds all chats and chat state.
export default function ChatSidebar() {
    const chatSidebarOpen = useDataStoreValue('Chat', state => state.sidebarOpen);
    const allChats = useDataStoreValue('Chat', state => state.chats);
    const chats = useMemo(() => 
        allChats.toSorted((a, b) => b.lastDate - a.lastDate), 
    [allChats])
    const [focusedChatID, setFocusedChatID] = useState<string | null>(null);
    const focusedChat = (focusedChatID ? chats.find(c => c.id === focusedChatID) : null) || null;

    // When a chat is removed, if the chat was focused, unfocus it.
    useEffect(() => AppState.Chat.onEvent('chatRemoved', e => {
        setFocusedChatID(v => v === e.chat.id ? null : v);
    }), [])

    // When an external component wants to focus a chat in the sidebar, attempt to do so.
    useEffect(() => AppState.Chat.onEvent('requestChatSidebarFocusChat', e => {
        setFocusedChatID(e.id);
    }), [])

    return (
        <Sidebar open={chatSidebarOpen} 
                 onCloseRequested={() => AppState.Chat.closeSidebar()} 
                 title={<ChatTitle focusedChat={focusedChat} onUnfocusChatRequested={() => setFocusedChatID(null)}/>}
                 from={SidebarDirection.Right} 
                 sx={{width: 'min(100vw, 30em)', height: '100vh', maxHeight: '100vh'}}>
            {!chats.length ? 
                <Typography sx={{margin: 1}}>No chats currently, start a chat by entering a coordinate and a prompt!</Typography> : 
                    focusedChat ? <ChatView chat={focusedChat}/> : <ChatList chats={chats} onFocusChatRequested={id => setFocusedChatID(id)}/>}
        </Sidebar>
    )
}