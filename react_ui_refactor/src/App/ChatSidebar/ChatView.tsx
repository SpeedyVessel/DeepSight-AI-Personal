import { Box, IconButton, Paper, SxProps, TextField } from "@mui/material";
import { Chat, ChatMessageSource } from "../types";
import { Send } from "@mui/icons-material";
import { useState } from "react";

export interface ChatViewProps {
    onSendMessage: (message: string) => void;
    readonly disableInput?: boolean;
    readonly chat: Chat;
}

const UserMessageStyle: SxProps = {
    maxWidth: '75%',
    position: 'relative',
    padding: 1,
    marginLeft: 'auto'
}

const SystemMessageStyle: SxProps = {
    width: '100%',
    position: 'relative'
}

export default function ChatView({onSendMessage, disableInput, chat}: ChatViewProps) {
    const [inputText, setInputText] = useState("");
    return (
        <Paper elevation={2} sx={{width: '100%', height: '100%'}}>
            <Box sx={{display: 'flex', flexDirection: 'column', width: '100%', height: '100%', overflow: 'hidden'}}>
                <Box id="message-container" sx={{flexGrow: 1, width: '100%', display: 'flex', flexDirection: 'column', gap: 1, padding: 1, minHeight: 0, overflowY: 'auto'}}>
                    {chat?.messages.map(msg => 
                        <Paper  key={msg.id} 
                                sx={msg.source === ChatMessageSource.System ? SystemMessageStyle : UserMessageStyle} 
                                elevation={msg.source === ChatMessageSource.System ? 2 : 12}>
                            {msg.data}
                        </Paper>
                    )}
                </Box>
                <Box id="input-container" sx={{display: "flex", width: '100%', flexDirection: 'row', minHeight: 0}}>
                    <TextField  placeholder="Ask a question..." 
                                variant="outlined" 
                                sx={{flexGrow: 1}} 
                                onChange={(event) => { setInputText(event.target.value)}} 
                                disabled={disableInput}/>
                    <IconButton onClick={() => inputText && onSendMessage(inputText)}><Send/></IconButton>
                </Box>
            </Box>
        </Paper>
    )
}