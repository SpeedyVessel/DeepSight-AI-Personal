import { useEffect } from "react";
import { EditableTypography, Sidebar, SidebarDirection } from "../../MiscElements";
import Typography from "@mui/material/Typography";
import ChatList from "./ChatList";
import ChatView from "./ChatView";
import { Box, Button, Icon, IconButton } from "@mui/material";
import { ArrowBack, Close, Delete, Download } from "@mui/icons-material";
import { useDataStoreValue } from "../DataStore";

// Default chat title that's shown when a chat isn't selected (ChatList is in view).
// AI bugfix- fix regression with 'Chat' title size after ChatTitle refactor.
function DefaultChatTitle() {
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

// Helper for the sidebar title with all of the buttons when in a ChatView (individual chat).
function ChatTitle() {
    const chats = useDataStoreValue('Chat', state => state.chats);
    const chatIndex = useDataStoreValue('Chat', state => state.chatIndex);

    if(chatIndex < 0 || chatIndex >= chats.length) return <DefaultChatTitle />;
    const chat = chats[chatIndex];
    if(!chat) return <DefaultChatTitle />;

    // Handles name change requests for the chat.
    const onNameChange = (newName: string) => {
        if(AppState.Chat.setChatName(chat.id, newName)) {
            console.error("Failed to set chat name to " + newName);
        }
    };

    return (
        <Box sx={{display: "grid", gridTemplateColumns: 'max-content 1fr max-content', flex: '0 0 auto', padding: 1, paddingBottom: 0, alignItems: 'center', cursor: 'default'}}>
            <Box sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyItems: 'left'}}>
                <IconButton onClick={AppState.Chat.unfocusChatInSidebar} title="Go back to chat list">
                    <ArrowBack/>
                </IconButton>
                <IconButton disabled>
                    <Icon/>
                </IconButton>
            </Box>
            <EditableTypography sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyItems: 'center', textOverflow: 'ellipsis', justifyContent: 'center'}} onTextChange={onNameChange}>
                {chat.name}
            </EditableTypography>
            <Box sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyContent: 'right'}}>
                <IconButton onClick={() => AppState.Chat.removeChat(chat.id)} title="Remove Chat">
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
    const chatIndex = useDataStoreValue('Chat', state => state.chatIndex);
    const hasFocusedChat = chatIndex >= 0 && chatIndex < chats.length;

    // Removes chats associated with a marker when that marker is removed.
    useEffect(() => AppState.MapData.onEvent('markerRemoved', ({marker}) => {
        const affectedChats = AppState.Chat.getChatsForMarker(marker);
        affectedChats.forEach(c => AppState.Chat.removeChat(c.id));
    }), []);

    //AI-Generated fix: removes chats associated with a route when that route is removed.
    useEffect(() => AppState.Navigation.onEvent('removeRoute', ({routeId}) => {
        const affectedChats = AppState.Chat.getChats().filter(c => c.isForRoute && c.linkedId === routeId);
        affectedChats.forEach(c => AppState.Chat.removeChat(c.id));
    }), []);

    return (
        <Sidebar open={chatSidebarOpen} 
                 onCloseRequested={() => AppState.Chat.closeSidebar()} 
                 title={<ChatTitle />}
                 from={SidebarDirection.Right} 
                 sx={{width: 'min(100vw, 30em)', height: '100vh', maxHeight: '100vh'}}>
            {!chats.length ? 
                <Typography sx={{margin: 1}}>No chats currently, start a chat by entering a coordinate and a prompt!</Typography> : 
                    hasFocusedChat ? <ChatView/> : <ChatList/>}
        </Sidebar>
    )
}
