import { useEffect, useState } from "react";
import { Sidebar, SidebarDirection } from "../../MiscElements";
import { useAppContext } from "../AppContext";
import { AppSidebar } from "../types";
import Typography from "@mui/material/Typography";

export default function ChatSidebar() {
    const [chatSidebarOpen, setChatSidebarOpen] = useState(false);
    const AppContext = useAppContext();

    useEffect(() => 
        AppContext.emit({type: 'appSidebarVisibilityChanged', sidebar: AppSidebar.Chat, visible: chatSidebarOpen}), 
    [chatSidebarOpen, AppContext]);

    useEffect(() => {
        return AppContext.ChatSidebar.register({
            open: () => {
                setChatSidebarOpen(true);
                return true;
            },
            close: () => {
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