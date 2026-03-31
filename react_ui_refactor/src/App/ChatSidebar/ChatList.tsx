import { IconButton, List, ListItem, ListItemButton, ListItemIcon, ListItemText, Paper } from "@mui/material";
import { Chat } from "../types";
import { Delete, KeyboardDoubleArrowRight } from "@mui/icons-material";
import { useDataStoreValue } from "../DataStore";
import { useCallback } from "react";


export interface ChatListProps {
    chats: ReadonlyArray<Readonly<Chat>>;
    onDeleteRequested: (id: string) => void;
    onNavigateRequested: (id: string) => void;
}

export default function ChatList() {
    const chats = useDataStoreValue('Chat', state => state.chats);
    const markers = useDataStoreValue('MapData', state => state.markers);

    const resolveName = useCallback((chat: Chat) => {
        const marker = markers.get(chat.markerId);
        return marker ? (marker.name || marker.mgrs) : "Unknown location";
    }, [markers]);
    
    return (
        <Paper sx={{width: '100%'}} elevation={0}>
            <List sx={{width: '100%'}}>
                {chats.map((chat, index) => (
                    <ListItem  onClick={() => AppState.Chat.focusChatInSidebar(chat.id)} 
                                key={chat.id} 
                                secondaryAction={<IconButton edge='end' onClick={(e) => {e.stopPropagation(); AppState.Chat.removeChat(chat.id)}}><Delete/></IconButton>}>
                        <ListItemIcon>
                            <KeyboardDoubleArrowRight />
                        </ListItemIcon>
                        <ListItemText primary={resolveName(chat)} secondary={new Intl.DateTimeFormat().format(chat.lastDate)}/>
                    </ListItem>
                ))}
            </List>
        </Paper>
    )
}
