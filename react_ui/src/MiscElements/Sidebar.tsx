import { Box, Button, Divider, IconButton, Paper, SxProps, Theme, Typography, useTheme } from "@mui/material";
import CloseIcon from '@mui/icons-material/Close';
import { ReactNode, useEffect, useRef, useState } from "react";
import { Download } from "@mui/icons-material";

// Direction enum that indicates which side of the screen the sidebar comes out from.
export enum SidebarDirection {
    Left,
    Right,
    Top,
    Bottom
}

// Props for Sidebar component.
export interface SidebarProps {
    // Content of the component.
    children: ReactNode;

    // Title of the sidebar. If not a string, then you must handle making 'helper' buttons (back, close, etc).
    title?: string | ReactNode;

    // Direction the sidebar comes out from.
    from?: SidebarDirection;

    // Whether the sidebar is currently open.
    open?: boolean;

    // Callback invoked when the 'close' button is clicked. No effect when 'title' isn't a string.
    onCloseRequested?: () => void; 

    // MUI style to forward. Some things may get overwritten to facilitate transforms.
    sx?: SxProps;

    // If given, an export button will appear next to the close button, and this callback is called when clicked. No effect if `title` is not a string. 
    onExport?: () => void; 
}

let sidebarCounter = 1; // used for assigning a numerical ID to each Sidebar, incremented on each new sidebar. Used for zIndex/depth calculation
const BASE_ZINDEX = 1000; // base zIndex for the first sidebar, each subsequent active sidebar will be stacked on top with a higher zIndex

// Used to dynamically update the zindices of active sidebars as they are opened and closed, 
// ensuring the most recently opened sidebar is always on top and zindex values stay consistent.
// There may be better ways to approach/optimize this, but this is a simple solution that works for now.
// If you're wondering 'why bother shifting down zindices at all, why not just keep incrementing for each new sidebar 
// and never reuse old zindices?' - this is to prevent zIndex values from growing indefinitely as sidebars are opened and closed over time, 
// which could potentially lead to issues if the zIndex values become too large, and there's the issue that we don't want zIndexSetters to
// linger in the array if the element should be destroyed, and we also don't want an indefinitely growing sparse array with undefined values, 
// so we need to shift them down so zIndex calculations stay correct and the array stays minimal. 
class SidebarManager {
    public static assignZIndex(sidebarId: number, zIndexSetter: (zIndex: number) => void) {
        // check if the sidebar is already in the active sidebars list
        const existingSidebarIndex = this.#activeSidebars.findIndex(s => s.id === sidebarId);
        if (existingSidebarIndex !== -1) {
            this.#activeSidebars[existingSidebarIndex].zIndexSetter = zIndexSetter; // update the zIndexSetter reference in case it's changed
            return;
        }

        this.#activeSidebars.push({id: sidebarId, zIndexSetter});
        zIndexSetter(BASE_ZINDEX + this.#activeSidebars.length - 1);
    }

    public static popSidebar(sidebarId: number) {
        const index = this.#activeSidebars.findIndex(s => s.id === sidebarId);
        if (index === -1) return; // sidebar not found, nothing to pop
        this.#activeSidebars.splice(index, 1);

        // shift zindices down as needed
        for(let i = index; i < this.#activeSidebars.length; i++) {
            this.#activeSidebars[i].zIndexSetter(BASE_ZINDEX + i);
        }
    }

    static #activeSidebars: {id: number, zIndexSetter: (zIndex: number) => void}[] = []; // can be improved with custom set implementation
}

// declare all styles that could be used
const COMMON_STYLE: SxProps = { position: 'absolute', transition: 'transform 0.3s ease-out' } // absolute may not be the best here
const VERTICAL_COMMON: SxProps = { height: '100vh', ...COMMON_STYLE }
const FROM_LEFT_OPEN_STYLE: SxProps = { transform: 'translateX(0)', ...VERTICAL_COMMON }
const FROM_LEFT_CLOSED_STYLE: SxProps = { transform: 'translateX(-100%)', ...VERTICAL_COMMON }
const FROM_RIGHT_OPEN_STYLE: SxProps = { transform: 'translateX(0)', ...VERTICAL_COMMON, right: 0 }
const FROM_RIGHT_CLOSED_STYLE: SxProps = { transform: 'translateX(100%)', ...VERTICAL_COMMON, right: 0 }
const HORIZONTAL_COMMON: SxProps = { width: '100vw', ...COMMON_STYLE }
const FROM_TOP_OPEN_STYLE: SxProps = { transform: 'translateY(0)', ...HORIZONTAL_COMMON }
const FROM_TOP_CLOSED_STYLE: SxProps = { transform: 'translateY(-100%)', ...HORIZONTAL_COMMON }
const FROM_BOTTOM_OPEN_STYLE: SxProps = { transform: 'translateY(0)', ...HORIZONTAL_COMMON, bottom: 0 }
const FROM_BOTTOM_CLOSED_STYLE: SxProps = { transform: 'translateY(100%)', ...HORIZONTAL_COMMON, bottom: 0 }

// helper function to resolve the correct styles based on the sidebar's direction and open/closed state
// room for improvement with useMemo or something similar
function resolveStyles(theme: Theme, from: SidebarDirection, zIndex: number, hasTitle: boolean, sx?: SxProps, open?: boolean): SxProps {
    let resolvedSx: SxProps = {};
    if(typeof sx === 'function') {
        resolvedSx = sx(theme);
    }
    else if (Array.isArray(sx)) {
        resolvedSx = sx.reduce((acc, item) => ({...acc, ...(typeof item === 'function' ? item(theme) : item)}), {});
    }
    else resolvedSx = sx || {};

    let style: object = {};
    switch(from) {
        case SidebarDirection.Left: {
            style = open ? {...FROM_LEFT_OPEN_STYLE, zIndex: zIndex} : {...FROM_LEFT_CLOSED_STYLE, zIndex: zIndex};
            break;
        }
        case SidebarDirection.Right: { 
            style = open ? {...FROM_RIGHT_OPEN_STYLE, zIndex: zIndex} : {...FROM_RIGHT_CLOSED_STYLE, zIndex: zIndex}; 
            break;
        }
        case SidebarDirection.Top: {
            style = open ? {...FROM_TOP_OPEN_STYLE, zIndex: zIndex} : {...FROM_TOP_CLOSED_STYLE, zIndex: zIndex};
            break;
        }
        case SidebarDirection.Bottom: {
            style = open ? {...FROM_BOTTOM_OPEN_STYLE, zIndex: zIndex} : {...FROM_BOTTOM_CLOSED_STYLE, zIndex: zIndex};
            break;
        }
    }

    // title implies from = left or right, so add vertical flex
    if(hasTitle) style = {...style, display: 'flex', flexDirection: 'column', gap: 1};

    // let passed in sx override any of the default styles if there are conflicts
    return {...style, ...resolvedSx};
}
    
// Generic sidebar component that can be used for both the chat and navigation sidebars, as well as any future sidebars we may want to add. 
// Handles the sliding in and out animation, as well as the zIndex stacking of multiple open sidebars.
export default function Sidebar({ children, onCloseRequested, sx, title, open, from = SidebarDirection.Left, onExport }: SidebarProps) {
    if(children === undefined || children === null) 
        throw new Error("Sidebar component requires children to render");

    if(title && (from === SidebarDirection.Top || from === SidebarDirection.Bottom)) 
        throw new Error("Sidebar title is not supported for sidebars from top or bottom");

    if(onCloseRequested && (from === SidebarDirection.Top || from === SidebarDirection.Bottom))
        throw new Error("onCloseRequested callback is not supported for sidebars from top or bottom");

    const [currentZIndex, setCurrentZIndex] = useState(BASE_ZINDEX);

    const uuid = useRef(sidebarCounter++); // used for depth tracking, not using useId since it needs to be stable between renders

    // keep active sidebar stack in sync with open/closed state.
    useEffect(() => {
        if (open) {
            SidebarManager.assignZIndex(uuid.current, setCurrentZIndex);
            return;
        }

        SidebarManager.popSidebar(uuid.current);
    }, [open]);

    // ensure stale setter references are removed on unmount.
    useEffect(() => {
        return () => {
            SidebarManager.popSidebar(uuid.current);
        };
    }, []);

    const theme = useTheme();
    // TODO maybe if the sidebar gains focus, we should move it to the top of the stack? slippery slope with nested sidebars though
    if(title)
        if(typeof title === 'string')
            return (
                <Paper sx={resolveStyles(theme, from, currentZIndex, true, sx, open)} elevation={1}>
                    <Box id="title-container" sx={{display: 'flex', flexDirection: 'row', flex: '0 0 auto', minHeight: 0, padding: 1, paddingBottom: 0, alignItems: 'center', cursor: 'default'}}>
                        <Typography variant="h5" component="div" sx={{flexGrow: 1}}>{title}</Typography>
                        <Button variant="contained" onClick={() => onExport?.()} sx={{flexGrow: 0, flexShrink: 0, display: onExport ? undefined : 'none'}} title="Export">
                            Export
                        </Button>
                        <IconButton onClick={() => onCloseRequested?.()} sx={{flexGrow: 0, flexShrink: 0}} title="Close Sidebar">
                            <CloseIcon />
                        </IconButton>
                    </Box>
                    <Divider flexItem  sx={{ flex: '0 0 auto' }} />
                    <Box id="content-container" sx={{flex: '1', minHeight: 0, overflowY: 'auto'}}>
                        {children}
                    </Box>
                </Paper>
            )
        else
            return (
                <Paper sx={resolveStyles(theme, from, currentZIndex, true, sx, open)} elevation={1}>
                    {title}
                    <Divider flexItem  sx={{ flex: '0 0 auto' }} />
                    <Box id="content-container" sx={{flex: '1 1 auto', minHeight: 0, overflowY: 'auto'}}>
                        {children}
                    </Box>
                </Paper>
            )

    return (
        <Box sx={resolveStyles(theme, from, currentZIndex, false, sx, open)}>
            {children}
        </Box>
    );
}
