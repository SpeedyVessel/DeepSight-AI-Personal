import { CircularProgress, Icon, IconButton, List, ListItem, ListItemButton, ListItemIcon, ListItemText, Paper } from "@mui/material";
import { Chat } from "../types";
import { Delete, FiberManualRecord, KeyboardDoubleArrowRight } from "@mui/icons-material";
import { useDataStoreValue } from "../DataStore";
import { useCallback } from "react";
import { EditableTypography } from "../../MiscElements";

export interface ChatListProps {
    chats: ReadonlyArray<Readonly<Chat>>;
    onDeleteRequested: (id: string) => void;
    onNavigateRequested: (id: string) => void;
}

// Component for rendering the list of chats in the chat sidebar. 
// Each chat is rendered as a ListItem with the chat's name and last message date, and has buttons to navigate to the chat and to delete the chat.
export default function ChatList() {
    const chats = useDataStoreValue('Chat', state => state.chats);

    // Helper for rendering a chat's name as an EditableTypography, which allows renaming the chat.
    const resolveName = useCallback((chat: Chat) => {
        return (
            <EditableTypography variant="subtitle1" onTextChange={(newName) => {
                if(AppState.Chat.setChatName(chat.id, newName)) {
                    console.error("Failed to set chat name to " + newName);
                }
            }} onClick={(e) => e.stopPropagation()}>
                {chat.name}
            </EditableTypography>
        )
    }, []);

    return (
        <Paper sx={{width: '100%'}} elevation={0}>
            <List sx={{width: '100%'}}>
                {chats.map((chat, index) => (
                    <ListItem   onClick={() => AppState.Chat.focusChatInSidebar(chat.id)} 
                                key={chat.id} 
                                secondaryAction={
                                    <IconButton edge='end' onClick={(e) => {e.stopPropagation(); AppState.Chat.removeChat(chat.id)}} title="Remove Chat">
                                        <Delete/>
                                    </IconButton>}
                                className="hover-auto">
                        <ListItemIcon>
                            {chat.unread ? <FiberManualRecord /> : chat.loadingText ? <CircularProgress /> : <Icon />}
                        </ListItemIcon>
                        <ListItemText primary={resolveName(chat)} secondary={new Intl.DateTimeFormat().format(chat.lastDate)}/>
                    </ListItem>
                ))}
            </List>
        </Paper>
    )
}
