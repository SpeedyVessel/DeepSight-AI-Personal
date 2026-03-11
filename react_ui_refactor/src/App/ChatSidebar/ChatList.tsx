import { IconButton, List, ListItem, ListItemButton, ListItemIcon, ListItemText, Paper } from "@mui/material";
import { Chat } from "../types";
import { Delete, KeyboardDoubleArrowRight } from "@mui/icons-material";

export interface ChatListProps {
    chats: ReadonlyArray<Readonly<Chat>>;
    onDeleteRequested: (id: string) => void;
    onNavigateRequested: (id: string) => void;
}

export default function ChatList({chats, onDeleteRequested, onNavigateRequested}: ChatListProps) {
    return (
        <Paper sx={{width: '100%'}} elevation={0}>
            <List sx={{width: '100%'}}>
                {chats.map((chat, index) => (
                    <ListItem  onClick={() => onNavigateRequested(chat.id)} 
                                key={index} 
                                secondaryAction={<IconButton edge='end' onClick={(e) => {e.stopPropagation(); onDeleteRequested(chat.id)}}><Delete/></IconButton>}>
                        <ListItemIcon>
                            <KeyboardDoubleArrowRight />
                        </ListItemIcon>
                        <ListItemText primary={chat.marker.mgrs} secondary={new Intl.DateTimeFormat().format(chat.lastDate)}/>
                    </ListItem>
                ))}
            </List>
        </Paper>
    )
}