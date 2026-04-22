import { useEffect, useState } from "react";
import { EditableTypography, Sidebar, SidebarDirection } from "../../MiscElements";
import Typography from "@mui/material/Typography";
import ChatList from "./ChatList";
import ChatView from "./ChatView";
import { Box, Button, Icon, IconButton } from "@mui/material";
import { ArrowBack, Close, Delete } from "@mui/icons-material";
import { useDataStoreValue } from "../DataStore";
import { Chat } from "../types";

// Default chat title that's shown when a chat isn't selected (ChatList is in view).
// AI bugfix- fix regression with 'Chat' title size after ChatTitle refactor.
export function DefaultChatTitle() {
    return (
        <Box id="title-container" sx={{display: 'flex', flexDirection: 'row', flex: '0 0 auto', minHeight: 0, padding: 1, paddingBottom: 0, alignItems: 'center', cursor: 'default'}}>
            <Typography variant="h5" component="div" sx={{flexGrow: 1}}>Chat</Typography>
            <Button variant="contained" onClick={AppState.Chat.exportData} sx={{flexGrow: 0, flexShrink: 0}} title="Export">
                Export
            </Button>
            <IconButton onClick={AppState.Chat.closeSidebar} sx={{flexGrow: 0, flexShrink: 0}} title="Close Sidebar">
                <Close />
            </IconButton>
        </Box>
    );
}

// Props for ChatTitle
export interface ChatTitleProps {
    onUnfocusChatRequested: () => void; // When showing a ChatView, this is called when the user wants to go back to the ChatList.
    readonly focusedChat: Chat | null // When showing a ChatView, this is the current Chat being rendered.
}

// Helper for the sidebar title with all of the buttons when in a ChatView (individual chat).
export function ChatTitle({onUnfocusChatRequested, focusedChat}: ChatTitleProps) {
    if(!focusedChat) return <DefaultChatTitle />;

    // Handles name change requests for the chat.
    const onNameChange = (newName: string) => {
        if(AppState.Chat.setChatName(focusedChat.id, newName)) {
            console.error("Failed to set chat name to " + newName);
        }
    };

    return (
        <Box sx={{display: "grid", gridTemplateColumns: 'max-content 1fr max-content', flex: '0 0 auto', padding: 1, paddingBottom: 0, alignItems: 'center', cursor: 'default'}}>
            <Box sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyItems: 'left'}}>
                <IconButton onClick={onUnfocusChatRequested} title="Go back to chat list">
                    <ArrowBack/>
                </IconButton>
                <IconButton disabled>
                    <Icon/>
                </IconButton>
            </Box>
            <EditableTypography sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyItems: 'center', textOverflow: 'ellipsis', justifyContent: 'center'}} onTextChange={onNameChange}>
                {focusedChat.name}
            </EditableTypography>
            <Box sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyContent: 'right'}}>
                <IconButton onClick={() => AppState.Chat.removeChat(focusedChat.id)} title="Remove Chat">
                    <Delete/>
                </IconButton>
                <IconButton onClick={AppState.Chat.closeSidebar} title="Close Sidebar">
                    <Close/>
                </IconButton>
            </Box>
        </Box>
    )
}

// Component that holds all chats and chat state.
export default function ChatSidebar() {
    const chatSidebarOpen = useDataStoreValue('Chat', state => state.sidebarOpen);
    const chats = useDataStoreValue('Chat', state => state.chats);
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
                    focusedChat ? <ChatView chat={focusedChat}/> : <ChatList/>}
        </Sidebar>
    )
}