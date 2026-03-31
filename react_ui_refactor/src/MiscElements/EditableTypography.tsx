import { Typography, TypographyProps } from "@mui/material";
import { useCallback, useEffect, useRef, useState } from "react";

export type EditableTypographyProps = TypographyProps & {
    onTextChange: (newValue: string) => void;
}

// Gemini-generated/MDN code for selecting text content of an element
function selectElementContents(el: HTMLElement) {
    // Check if window.getSelection is supported (modern browsers)
    const selection = window.getSelection();
    if (!selection) return;
    const range = document.createRange();
    range.selectNodeContents(el);
    selection.removeAllRanges();
    selection.addRange(range);
}

export function EditableTypography(props: EditableTypographyProps) {
    const [contentEditable, setContentEditable] = useState(false);
    const nameRef = useRef<HTMLSpanElement>(null);
    const beforeBlurValue = useRef("");
    
    const onNameDoubleClick = useCallback((e: React.MouseEvent<HTMLSpanElement>) => {
        setContentEditable(true);
        beforeBlurValue.current = e.currentTarget.textContent ?? "";
        selectElementContents(e.currentTarget);
        e.stopPropagation();
    }, []);

    const onNameBlur = useCallback((e: React.FocusEvent<HTMLSpanElement>) => {
        setContentEditable(false);
        const current = e.currentTarget.textContent ?? "";
        if(!current) return e.currentTarget.textContent = beforeBlurValue.current; // prevent empty value
        else if(beforeBlurValue.current === e.currentTarget.textContent) return; // no change
        props.onTextChange(e.currentTarget.textContent ?? "");
    }, [props, props.onTextChange]);

    const onEnterPressed = useCallback((e: React.KeyboardEvent<HTMLSpanElement>) => {
        if(e.key === 'Enter') {
            e.currentTarget.blur();
            e.preventDefault();
        }
    }, []);

    useEffect(() => {
        if(contentEditable) {
            nameRef.current?.focus();
        }
    }, [contentEditable])

    const sx = props.sx ? {...props.sx, cursor: 'pointer'} : { cursor: 'pointer'};
    const newProps: TypographyProps = {...props};
    delete (newProps as any).onTextChange;
    return (
        <Typography className="hover-auto" title="Double-click to edit" {...newProps} sx={sx} ref={nameRef} contentEditable={contentEditable} onDoubleClick={onNameDoubleClick} onBlur={onNameBlur} onKeyDown={onEnterPressed} suppressContentEditableWarning={true}/>
    )
}