import { Box, CircularProgress, Icon, IconButton, List, ListItem, ListItemIcon, ListItemText, Paper } from "@mui/material";
import { Chat } from "../types";
import { Delete, FiberManualRecord } from "@mui/icons-material";
import { useDataStoreValue } from "../DataStore";
import { useCallback, useMemo } from "react";
import { EditableTypography } from "../../MiscElements";

// Props for chat list
export interface ChatListProps {
    filter?: (chat: Chat) => boolean; // Optional filter function to apply to chat list. Return true to keep the chat in the list.
}

// DateTime options for chat list rendering.
const timeFormat: Intl.DateTimeFormatOptions = {
    month: 'numeric', 
    day:'numeric', 
    year: 'numeric', 
    hour: 'numeric', 
    minute: 'numeric', 
    second: 'numeric'
}

// Component for rendering the list of chats in the chat sidebar. 
// Each chat is rendered as a ListItem with the chat's name and last message date, and has buttons to navigate to the chat and to delete the chat.
export default function ChatList({filter}: ChatListProps) {
    const allChats = useDataStoreValue('Chat', state => state.chats);
    const chats = useMemo(() => {
        if(!filter) return allChats.toSorted((a, b) => b.lastDate - a.lastDate);
        return allChats.filter(filter).sort((a, b) => b.lastDate - a.lastDate);
    }, [allChats, filter])

    // Helper for rendering a chat's name as an EditableTypography, which allows renaming the chat.
    const resolveName = useCallback((chat: Chat) => {
        return (
            <Box sx={{display: 'inline-flex', maxWidth: '100%'}}>
                <EditableTypography sx={{whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', minWidth: 0}} variant="subtitle1" onTextChange={(newName) => {
                    if(AppState.Chat.setChatName(chat.id, newName)) {
                        console.error("Failed to set chat name to " + newName);
                    }
                }} onClick={(e) => e.stopPropagation()}>
                    {chat.name}
                </EditableTypography>
            </Box>
        )
    }, []);

    return (
        <Paper sx={{width: '100%'}} elevation={0}>
            <List sx={{width: '100%'}}>
                {chats.map(chat => (
                    <ListItem   onClick={() => AppState.Chat.focusChatInSidebar(chat.id)} 
                                key={chat.id} 
                                secondaryAction={
                                    <IconButton edge='end' onClick={(e) => {e.stopPropagation(); AppState.Chat.removeChat(chat.id)}} title="Remove Chat">
                                        <Delete/>
                                    </IconButton>}
                                className="hover-auto">
                        <ListItemIcon>
                            {chat.loadingText ? <CircularProgress /> : chat.unread ? <FiberManualRecord /> : <Icon/>}
                        </ListItemIcon>
                        <ListItemText primary={resolveName(chat)} secondary={new Intl.DateTimeFormat(undefined, timeFormat).format(chat.lastDate)}/>
                    </ListItem>
                ))}
            </List>
        </Paper>
    )
}
