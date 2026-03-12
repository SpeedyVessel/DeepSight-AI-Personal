import { useEffect, useState } from "react";
import { Sidebar, SidebarDirection } from "../../MiscElements";
import { useAppContext } from "../AppContext";
import { AppSidebar, Chat, ChatFailure, ChatFailureComponent, ChatMessage, ChatMessageSource } from "../types";
import Typography from "@mui/material/Typography";
import ChatList from "./ChatList";
import ChatView from "./ChatView";
import { Box, Icon, IconButton } from "@mui/material";
import { ArrowBack, Close, Delete } from "@mui/icons-material";

let tested = false;

// Helper enum for event queue
enum PendingEventType {
    AddChat,
    RemoveChat,
    AddMessage
}

// Type of objects in the event queue
interface PendingChatEvent {
    type: PendingEventType;
    data: object;
}

// Event queue. Basically, whenever a command that triggers an event happens, we enqueue the event to be dispatched
// and trigger all of the registered callbacks in a side effect. This is so that callbacks registered with the AppContext
// always run with the latest state information. For instance, if you add a callback for when a new chat is added, then
// add a new chat through the command, you'd expect to be able to add a message to that chat, but without deferring it,
// you'd get an error since the chat instance doesn't exist yet.
let PendingChatEvents: PendingChatEvent[] = [];

// Helper for the sidebar title with all of the buttons when in a ChatView.
function ChatTitle(chatIndex: number, chats: Chat[], onBackRequested: () => void, onDeleteRequested: (id: string) => void, onCloseSidebarRequested: () => void) {
    if(chatIndex === -1) return "Chat";
    const chat = chats[chatIndex];
    if(!chat) return "Chat";

    return (
        <Box sx={{display: "grid", gridTemplateColumns: 'max-content 1fr max-content', flex: '0 0 auto', padding: 1, paddingBottom: 0, alignItems: 'center', cursor: 'default'}}>
            <Box sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyItems: 'left'}}>
                <IconButton onClick={onBackRequested}>
                    <ArrowBack/>
                </IconButton>
                <IconButton disabled>
                    <Icon/>
                </IconButton>
            </Box>
            <Box sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyItems: 'center', textOverflow: 'ellipsis', justifyContent: 'center'}}>
                {chat.marker.mgrs}
            </Box>
            <Box sx={{display: "flex", flexDirection: 'row', alignItems: 'center', justifyContent: 'right'}}>
                <IconButton onClick={() => onDeleteRequested(chat.id)}>
                    <Delete/>
                </IconButton>
                <IconButton onClick={onCloseSidebarRequested}>
                    <Close/>
                </IconButton>
            </Box>
        </Box>
    )
}

// Holds all chats and chat state.
export default function ChatSidebar() {
    const [chatSidebarOpen, setChatSidebarOpen] = useState(false); // whether the sidebar is open
    const [chatIndex, setChatIndex] = useState(-1); // the index of the current chat in the 'chats' state array. -1 means that we're viewing the chat list
    const [chats, setChats] = useState<Chat[]>([]); // the list of chat objects
    const [loading, setLoading] = useState(false); // whether or not the current ChatView should show the shimmering loading message.
    const AppContext = useAppContext();

    /** TESTING **/

    // setTimeout(() => {
    //     if(tested) return;
    //     tested = true;
    //     const id = crypto.randomUUID();
    //     AppContext.on('newChat', ev => {
    //         AppContext.ChatSidebar.newChatMessage(ev.chat.id, "This is roughly what an AI response would look like. It takes up the whole width, while user messages take up 75% of the width.", ChatMessageSource.System);
    //         AppContext.ChatSidebar.unfocusChatInSidebar();
    //     })
    //     AppContext.ChatSidebar.newChat({id, lat: 5, lon: 5, timestamp: Date.now(), mgrs: '18S UJ 23485 06471'})
    //     AppContext.ChatSidebar.newChat({id, lat: 5, lon: 5, timestamp: Date.now(), mgrs: '18S UJ 23485 06472'})
    // }, 5000);

    /*************/

    // Emits a visibility change event whenever the chatSidebarOpen state changes
    useEffect(() => 
        AppContext.emit({type: 'appSidebarVisibilityChanged', sidebar: AppSidebar.Chat, visible: chatSidebarOpen}), 
    [chatSidebarOpen, AppContext]);

    // Registers the command handlers
    useEffect(() => {
        return AppContext.ChatSidebar.register({
            openSidebar: () => {
                setChatSidebarOpen(true);
                return true;
            },
            closeSidebar: () => {
                setChatSidebarOpen(false);
                return true;
            },
            getChat: (id) => {
                return chats.find(v => v.id === id) ?? null;
            },
            getChatMessages: (chatId) => {
                return chats.find(v => v.id === chatId)?.messages ?? null;
            },
            getChats: () => {
                return chats;
            },
            getChatsForMarker: (marker) => {
                return chats.filter(v => v.marker.id === marker.id);
            },
            newChat: (marker) => {
                const newChat: Chat = {id: crypto.randomUUID(), startDate: Date.now(), lastDate: Date.now(), messages: [], marker: marker};
                // todo we might need to make a network request here during final integration, once the mechanisms behind chat storage/instantiation is made
                PendingChatEvents.push({type: PendingEventType.AddChat, data: newChat});
                setChats([newChat, ...chats]);
                setChatIndex(0);
                return true;
            },
            newChatMessage: (chatId, message, source, error) => {
                const chat = chats.find(v => v.id === chatId);
                if(!chat) {
                    const msg = `Failed to add message "${message}" with source ${source} and chat ID ${chatId}: Chat with ID not found!`;
                    AppContext.emit({type: 'chatFailed', source: ChatFailureComponent.Chat, failure: ChatFailure.UnknownChatId, errorMsg: msg});
                    console.log(msg);
                    return true;
                }

                const newMessage: ChatMessage = {
                    chatId: chatId,
                    data: message,
                    date: Date.now(),
                    id: crypto.randomUUID(),
                    source: source,
                    isError: error
                }

                // If the user sent a message, then we send it to the API and await a response, then recursively send the response as a message
                if(source === ChatMessageSource.User) {
                    setLoading(true);
                    Endpoint.analyze({grid: chat.marker.mgrs, query: message}).then(response => {
                        AppContext.ChatSidebar.newChatMessage(chatId, response.summary, ChatMessageSource.System);
                    }, reject => {
                        console.log(reject);
                        const stringifiedReject = reject.toString?.() ?? JSON.stringify(reject);
                        AppContext.emit({type: 'chatFailed', source: ChatFailureComponent.ChatMessage, failure: ChatFailure.RequestError, errorMsg: stringifiedReject});
                        AppContext.ChatSidebar.newChatMessage(chatId, stringifiedReject, ChatMessageSource.System, true);
                    }).finally(() => setLoading(false));
                }

                // @ts-ignore For some reason, the ide doesn't recognize that I already null checked 'chat'
                chat.messages = [...chat.messages, newMessage]
                PendingChatEvents.push({type: PendingEventType.AddMessage, data: newMessage});
                setChats([...chats]);
                return true;
            },
            focusChatInSidebar: (chatId) => {
                const index = chats.findIndex(v => v.id === chatId);
                if(index === -1) {
                    const msg = `Failed to focus chat with chat ID ${chatId}: Chat with ID not found!`;
                    AppContext.emit({type: 'chatFailed', source: ChatFailureComponent.Chat, failure: ChatFailure.UnknownChatId, errorMsg: msg})
                    console.log(msg);
                    return true;
                }
                setChatIndex(index);
                return true;
            },
            removeChat: (chatId) => {
                const chatIndexOfInput = chats.findIndex(v => v.id === chatId);
                if(chatIndexOfInput === -1) {
                    const msg = `Failed to remove chat with chat ID ${chatId}: Chat with ID not found!`;
                    AppContext.emit({type: 'chatFailed', source: ChatFailureComponent.Chat, failure: ChatFailure.UnknownChatId, errorMsg: msg})
                    console.log(msg);
                    return true;
                }

                PendingChatEvents.push({type: PendingEventType.RemoveChat, data: chats[chatIndexOfInput]})
                if(chatIndexOfInput === chatIndex) setChatIndex(-1);
                setChats(oldChats => oldChats.filter(v => v !== chats[chatIndexOfInput]));
                return true;
            },
            unfocusChatInSidebar: () => {
                setChatIndex(-1);
                return true;
            }
        });
    }, [AppContext, chats, chatIndex]);

    // Process pending chat events; we use a queue of pending events because events should only be emitted after the changes they make
    // propagate through react.
    useEffect(() => {
        PendingChatEvents.forEach(event => {
            switch(event.type) {
                case PendingEventType.AddChat: return AppContext.emit({type: 'newChat', chat: event.data as Chat})
                case PendingEventType.RemoveChat: return AppContext.emit({type: 'chatRemoved', chat: event.data as Chat})
                case PendingEventType.AddMessage: return AppContext.emit({type: 'newChatMessage', message: event.data as ChatMessage})
            }
        });
        PendingChatEvents = [];
    }, [chats, AppContext])

    return (
        <Sidebar open={chatSidebarOpen} 
                 onCloseRequested={() => setChatSidebarOpen(false)} 
                 title={ChatTitle(chatIndex, chats, AppContext.ChatSidebar.unfocusChatInSidebar, AppContext.ChatSidebar.removeChat, AppContext.ChatSidebar.closeSidebar)}
                 from={SidebarDirection.Right} 
                 sx={{width: '20vw', height: '100vh', maxHeight: '100vh'}}>
            {!chats.length ? 
                <Typography sx={{margin: 1}}>No chats currently, start a chat by entering a coordinate and a prompt!</Typography> : 
                    chatIndex === -1 ? 
                    <ChatList onDeleteRequested={AppContext.ChatSidebar.removeChat} 
                            onNavigateRequested={AppContext.ChatSidebar.focusChatInSidebar} 
                            chats={chats} />
                    : <ChatView chat={chats[chatIndex]} 
                                onSendMessage={(msg) => AppContext.ChatSidebar.newChatMessage(chats[chatIndex]?.id, msg, ChatMessageSource.User)}
                                showLoading={loading}/>}
        </Sidebar>
    )
}