import { Box, SxProps } from "@mui/material";
import { ReactNode, useRef, useState } from "react";

export enum SidebarDirection {
    Left,
    Right,
    Top,
    Bottom
}

export interface SidebarProps {
    children: ReactNode;
    title: string;
    from?: SidebarDirection;
    open?: boolean;
}

let sidebarCounter = 1; // used for assigning a numerical ID to each Sidebar, incremented on each new sidebar. Used for zIndex/depth calculation
const BASE_ZINDEX = 1000; // base zIndex for the first sidebar, each subsequent active sidebar will be stacked on top with a higher zIndex

// used to dynamically update the zindices of active sidebars as they are opened and closed, 
// ensuring the most recently opened sidebar is always on top and zindex values stay consistent.
// there may be better ways to approach/optimize this, but this is a simple solution that works for now.
// if you're wondering 'why bother shifting down zindices at all, why not just keep incrementing for each new sidebar 
// and never reuse old zindices?' - this is to prevent zIndex values from growing indefinitely as sidebars are opened and closed over time, 
// which could potentially lead to issues if the zIndex values become too large, and there's the issue that we don't want zIndexSetters to
// linger in the array if the element should be destroyed, and we also don't want an indefinitely growing sparse array with undefined values, 
// so we need to shift them down so zIndex calculations stay correct and the array stays minimal. 
class SidebarManager {
    public static assignZIndex(sidebarId: number, zIndexSetter: (zIndex: number) => void) {
        // check if the sidebar is already in the active sidebars list
        const existingSidebarIndex = this.#activeSidebars.findIndex(s => s.id === sidebarId);
        if (existingSidebarIndex !== -1) return; // sidebar is already active, no need to assign a new zIndex

        this.#activeSidebars.push({id: sidebarId, zIndexSetter});
        zIndexSetter(BASE_ZINDEX + this.#activeSidebars.length - 1);
    }

    public static popSidebar(sidebarId: number) {
        const index = this.#activeSidebars.findIndex(s => s.id === sidebarId);
        if (index === -1) return; // sidebar not found, nothing to pop
        this.#activeSidebars.splice(index, 1);

        // shift zindices down as needed
        for(let i = 0; i < this.#activeSidebars.length; i++) {
            this.#activeSidebars[i].zIndexSetter(BASE_ZINDEX + i);
        }
    }

    static #activeSidebars: {id: number, zIndexSetter: (zIndex: number) => void}[] = []; // can be improved with custom set implementation
}

// declare all styles that could be used
const COMMON_STYLE: SxProps = { position: 'absolute', transition: 'transform 0.3s ease-out', padding: 1 }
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

function resolveStyles(from: SidebarDirection, zIndex: number, open?: boolean): SxProps {
    switch(from) {
        case SidebarDirection.Left: return open ? {...FROM_LEFT_OPEN_STYLE, zIndex: zIndex} : {...FROM_LEFT_CLOSED_STYLE, zIndex:zIndex};
        case SidebarDirection.Right: return open ? {...FROM_RIGHT_OPEN_STYLE, zIndex: zIndex} : {...FROM_RIGHT_CLOSED_STYLE, zIndex: zIndex};
        case SidebarDirection.Top: return open ? {...FROM_TOP_OPEN_STYLE, zIndex: zIndex} : {...FROM_TOP_CLOSED_STYLE, zIndex: zIndex};
        case SidebarDirection.Bottom: return open ? {...FROM_BOTTOM_OPEN_STYLE, zIndex: zIndex} : {...FROM_BOTTOM_CLOSED_STYLE, zIndex: zIndex};
    }
}

export default function Sidebar({ children, title, open, from = SidebarDirection.Left }: SidebarProps) {
    if(!children) throw new Error("Sidebar component requires children to render");
    if(!title) throw new Error("Sidebar component requires a title to render");

    const [currentZIndex, setCurrentZIndex] = useState(BASE_ZINDEX); 

    const uuid = useRef(sidebarCounter++); // used for depth tracking

    // when going from open to closed, we might need to delay this call until after the closing animation completes, but for simplicity we'll just call it immediately for now.
    open ? SidebarManager.assignZIndex(uuid.current, setCurrentZIndex) : SidebarManager.popSidebar(uuid.current);

    return (
        <Box sx={resolveStyles(from, currentZIndex, open)}>
            {children}
        </Box>
    );
}