import { useEffect, useState } from "react";
import { Sidebar, SidebarDirection } from "../../MiscElements";
import { useAppContext } from "../AppContext";
import { AppSidebar, Chat, ChatFailure, ChatFailureComponent, ChatMessage, ChatMessageSource } from "../types";
import Typography from "@mui/material/Typography";
import ChatList from "./ChatList";
import ChatView from "./ChatView";
import { Box, Icon, IconButton } from "@mui/material";
import { ArrowBack, Close, Delete } from "@mui/icons-material";
import { useDataStoreValue } from "../DataStore";

// Helper for the sidebar title with all of the buttons when in a ChatView.
function ChatTitle() {
    const chats = useDataStoreValue('Chat', state => state.chats);
    const chatIndex = useDataStoreValue('Chat', state => state.chatIndex);
    const markers = useDataStoreValue('MapData', state => state.markers);

    if(chatIndex < 0 || chatIndex >= chats.length) return "Chat";
    const chat = chats[chatIndex];
    if(!chat) return "Chat";

    const marker = markers.get(chat.markerId);
    if(!marker) return "Chat";
    const title = marker.name || marker.mgrs;

    return (
        <Box sx={{display: "grid", gridTemplateColumns: 'max-content 1fr max-content', flex: '0 0 auto', padding: 1, paddingBottom: 0, alignItems: 'center', cursor: 'default'}}>
            <Box sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyItems: 'left'}}>
                <IconButton onClick={AppState.Chat.unfocusChatInSidebar}>
                    <ArrowBack/>
                </IconButton>
                <IconButton disabled>
                    <Icon/>
                </IconButton>
            </Box>
            <Box sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyItems: 'center', textOverflow: 'ellipsis', justifyContent: 'center'}}>
                {title}
            </Box>
            <Box sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyContent: 'right'}}>
                <IconButton onClick={() => AppState.Chat.removeChat(chat.id)}>
                    <Delete/>
                </IconButton>
                <IconButton onClick={AppState.Chat.closeSidebar}>
                    <Close/>
                </IconButton>
            </Box>
        </Box>
    )
}

// Holds all chats and chat state.
export default function ChatSidebar() {
    const chatSidebarOpen = useDataStoreValue('Chat', state => state.sidebarOpen);
    const chats = useDataStoreValue('Chat', state => state.chats);
    const chatIndex = useDataStoreValue('Chat', state => state.chatIndex);
    const hasFocusedChat = chatIndex >= 0 && chatIndex < chats.length;

    useEffect(() => AppState.MapData.onEvent('markerRemoved', ({marker}) => {
        const affectedChats = chats.filter(c => c.markerId === marker.id);
        affectedChats.forEach(c => AppState.Chat.removeChat(c.id));
    }), [chats]);

    return (
        <Sidebar open={chatSidebarOpen} 
                 onCloseRequested={() => AppState.Chat.closeSidebar()} 
                 title={ChatTitle()}
                 from={SidebarDirection.Right} 
                 sx={{width: '20vw', height: '100vh', maxHeight: '100vh'}}>
            {!chats.length ? 
                <Typography sx={{margin: 1}}>No chats currently, start a chat by entering a coordinate and a prompt!</Typography> : 
                    hasFocusedChat ? <ChatView/> : <ChatList/>}
        </Sidebar>
    )
}
