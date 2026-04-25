import { Box, CircularProgress, Icon, IconButton, List, ListItem, ListItemIcon, ListItemText, Paper } from "@mui/material";
import { Chat, DeepReadonly } from "../types";
import { Delete, FiberManualRecord } from "@mui/icons-material";
import { useCallback } from "react";
import { EditableTypography } from "../../MiscElements";

// Props for chat list
export interface ChatListProps {
    // The list of chats to render.
    readonly chats: DeepReadonly<Chat[]>

    // Callback invoked when a chat is clicked, with the intention of navigating to a ChatView
    // for the chat.
    onFocusChatRequested: (chatId: string) => void;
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
export default function ChatList({chats, onFocusChatRequested}: ChatListProps) {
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
        <Paper sx={{width: '100%', height: '100%', minHeight: 0, overflowY: 'auto'}} elevation={0}>
            <List sx={{width: '100%'}}>
                {chats.map(chat => (
                    <ListItem   onClick={() => onFocusChatRequested(chat.id)} 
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
