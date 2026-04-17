import { Box, Button, IconButton, Paper, SxProps, TextField, Typography, keyframes } from "@mui/material";
import { Chat, ChatMessage, ChatMessageSource } from "../types";
import { Send } from "@mui/icons-material";
import { FormEvent, KeyboardEvent, KeyboardEventHandler, useCallback, useEffect, useRef, useState } from "react";
import { styled } from '@mui/material/styles';
import { useDataStoreValue } from "../DataStore";
import Markdown from "react-markdown";

const UserMessageStyle: SxProps = {
    maxWidth: '75%',
    position: 'relative',
    padding: 1,
    marginLeft: 'auto',
    overflowWrap: 'break-word',
    wordWrap: 'break-word',
    hyphens: 'auto'
}

const SystemMessageStyle: SxProps = {
    width: '100%',
    position: 'relative',
    overflowWrap: 'break-word',
    wordWrap: 'break-word',
    hyphens: 'auto'
}

// Applies a red text color to error messages.
function ResolveMessageStyle(msg: ChatMessage) {
    let defStyle = msg.source === ChatMessageSource.System ? SystemMessageStyle : UserMessageStyle;
    if(msg.isError) defStyle = {...defStyle, color: 'red'};
    return defStyle;
}

/** AI-Generated shimmer text, will probably replace with something more elegant later **/
const shimmer = keyframes`
  0% { background-position: -200% 0; }
  100% { background-position: 200% 0; }
`;

const ShimmerText = styled(Typography)(({ theme }) => ({
  display: 'inline-block',
  background: `linear-gradient(90deg, #ccc 25%, #fff 50%, #ccc 75%)`,
  backgroundSize: '200% auto',
  color: 'transparent',
  WebkitBackgroundClip: 'text',
  backgroundClip: 'text',
  animation: `${shimmer} 2s linear infinite`
}));
/** End AI-Generated shimmer text **/

function ChatLoading({text = "Loading..."}: {text?: string}) {
    return (
        <ShimmerText>{text}</ShimmerText>
    )
}

const MarkdownAllowedElements = [
    "p",
    "br",
    "strong",
    "em",
    "del",
    "ul",
    "ol",
    "li",
    "code",
    "pre",
    "blockquote",
    "hr",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6"
];

// Renders a 'Chat' object as a list of messages between the user and the system.
// todo fix word wrap
export default function ChatView() {
    const [inputText, setInputText] = useState("");
    //const showLoading = useDataStoreValue('Chat', state => state.isLoading);
    const chatIndex = useDataStoreValue('Chat', state => state.chatIndex);
    const chats = useDataStoreValue('Chat', state => state.chats);
    const messageContainerRef = useRef<HTMLDivElement>()

    // AI-detected bugfix: stale or corrupted indices should not read past the chats array.
    if(chatIndex < 0 || chatIndex >= chats.length) return null;
    const chat = chats[chatIndex];
    //AI-Generated fix
    const routeChatIsBusy = !!chat.loadingText;

    // Callback for when the user sends a message. Only triggers onSendMessage when not empty.
    const send = useCallback(() => {
        if(inputText) { 
            AppState.Chat.newChatMessage(chat.id, inputText, ChatMessageSource.User)
            setInputText(""); 
        }
    }, [inputText, chat]);

    // Helper callback to send the message when the user hits the 'Enter' key.
    const sendIfEnterPressed = useCallback((event: KeyboardEvent) => {
        if(event.key === 'Enter') return send();
    }, [send]);

    // AI sugggestion - depend on chat.messages.length to scroll down to new messages, needs more testing though
    const scrollDownOnNewMessage = useEffect(() => {
        messageContainerRef.current?.scrollTo({top: messageContainerRef.current.scrollHeight, behavior: 'smooth'})
    }, [chat?.messages.length])

    return (
        <Paper elevation={2} sx={{width: '100%', height: '100%'}}>
            <Box sx={{display: 'flex', flexDirection: 'column', width: '100%', height: '100%', overflow: 'hidden'}}>
                <Box ref={messageContainerRef} id="message-container" sx={{flexGrow: 1, width: '100%', display: 'flex', flexDirection: 'column', gap: 1, padding: 1, minHeight: 0, overflowY: 'auto'}}>
                    {chat?.messages.map(msg =>
                        <Paper  key={msg.id} 
                                sx={ResolveMessageStyle(msg)} 
                                elevation={msg.source === ChatMessageSource.System ? 2 : 12}
                                className="markdown-container">
                                    <Markdown   allowedElements={MarkdownAllowedElements} 
                                                unwrapDisallowed={true} 
                                                components={{a: () => null, img: () => null}} /* Overkill with allowedElements, but can be useful*/>
                                       {msg.data} 
                                    </Markdown>
                        </Paper>
                    )}
                    {chat?.loadingText ? (<ChatLoading text={chat.loadingText}/>) : undefined}
                </Box>
                <Box id="input-container" sx={{display: "flex", width: '100%', flexDirection: 'row', minHeight: 0, flexShrink: 0, padding: 1, paddingTop: 0.5, gap: 1, borderTop: 1, borderColor: 'divider', backgroundColor: 'background.paper'}}>
                    {chat?.isForRoute ? (
                        <Button variant="contained" sx={{flexGrow: 1, minHeight: 48}} onClick={() => AppState.Chat.applyRouteAnalysisToChat(chat.id)} title="Reanalyze the route, discarding the current analysis" disabled={routeChatIsBusy}>
                            Reanalyze Route
                        </Button>) : (
                            [<TextField  placeholder="Ask a question..." 
                                variant="outlined" 
                                sx={{flexGrow: 1}} 
                                onChange={(event) => { setInputText(event.target.value)}} 
                                disabled={!!chat?.loadingText}
                                value={inputText}
                                onKeyUp={sendIfEnterPressed}/>,
                            <IconButton onClick={send}>
                                <Send/>
                            </IconButton>]
                        )
                    }
                </Box>
            </Box>
        </Paper>
    )
}