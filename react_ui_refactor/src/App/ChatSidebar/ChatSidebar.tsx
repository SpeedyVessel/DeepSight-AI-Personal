import { useEffect, useState } from "react";
import { Sidebar, SidebarDirection } from "../../MiscElements";
import { useAppContext } from "../AppContext";
import { AppSidebar } from "../types";
import Typography from "@mui/material/Typography";

export default function ChatSidebar() {
    const [chatSidebarOpen, setChatSidebarOpen] = useState(false);
    const AppContext = useAppContext();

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
            }
        });
    }, [AppContext]);

    return (
        <Sidebar open={chatSidebarOpen} onCloseRequested={() => setChatSidebarOpen(false)} title="Chat" from={SidebarDirection.Right} sx={{backgroundColor: 'lightblue', minWidth: '300px'}}>
            <Typography>Chat Goes Here</Typography>
        </Sidebar>
    )
}