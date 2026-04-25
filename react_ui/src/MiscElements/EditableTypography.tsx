import { Typography, TypographyProps } from "@mui/material";
import { useCallback, useEffect, useRef, useState } from "react";

// Props for EditableTypography.
export type EditableTypographyProps = TypographyProps & {
    // Callback for when text is committed to the EditableTypography.
    // Will not trigger with empty string; instead the EditableTypography reverts
    // to the old value.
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

// Wraps a Typography component with contentEditable and some event handlers to make it editable on double-click.
export function EditableTypography(props: EditableTypographyProps) {
    const [contentEditable, setContentEditable] = useState(false);
    const nameRef = useRef<HTMLSpanElement>(null);
    const beforeBlurValue = useRef(""); // Store the value before editing in case we need to revert (like if the user leaves it blank)

    // Makes the Typography contentEditable and focuses it on dblclick, also selects the text for easy editing. Called on double-click.
    const onNameDoubleClick = useCallback((e: React.MouseEvent<HTMLSpanElement>) => {
        setContentEditable(true);
        beforeBlurValue.current = e.currentTarget.textContent ?? "";
        selectElementContents(e.currentTarget);
        e.stopPropagation();
    }, []);

    // Clicking the Typography shouldn't do anything.
    const onNameClick = useCallback((e: React.MouseEvent<HTMLSpanElement>) => {
        e.stopPropagation();
    }, []);

    // Makes the Typography non-contentEditable and calls onTextChange if the text was changed. Called on blur (when the user clicks away or presses enter).
    // Much more efficient than listening in onInput.
    const onNameBlur = useCallback((e: React.FocusEvent<HTMLSpanElement>) => {
        setContentEditable(false);
        const current = e.currentTarget.textContent ?? "";
        if(!current) return e.currentTarget.textContent = beforeBlurValue.current; // prevent empty value
        else if(beforeBlurValue.current === e.currentTarget.textContent) return; // no change
        props.onTextChange(e.currentTarget.textContent ?? "");
    }, [props, props.onTextChange]);

    // When the user presses enter, blur the element to trigger the onNameBlur handler. This is a common UX pattern for contentEditable elements.
    const onEnterPressed = useCallback((e: React.KeyboardEvent<HTMLSpanElement>) => {
        if(e.key === 'Enter') {
            e.currentTarget.blur();
            e.preventDefault();
        }
    }, []);

    // When contentEditable is enabled, focus the element. This is needed for the user to start typing immediately after double-clicking.
    useEffect(() => {
        if(contentEditable) {
            nameRef.current?.focus();
        }
    }, [contentEditable])

    const sx = props.sx ? {...props.sx, cursor: 'pointer'} : { cursor: 'pointer'};
    const newProps: TypographyProps = {...props};
    delete (newProps as any).onTextChange; // Suppress react warning

    return (
        <Typography className="hover-auto" 
                    title="Double-click to edit" 
                    {...newProps} 
                    sx={sx} 
                    ref={nameRef} 
                    contentEditable={contentEditable} 
                    onDoubleClick={onNameDoubleClick} 
                    onBlur={onNameBlur} 
                    onKeyDown={onEnterPressed} 
                    suppressContentEditableWarning={true}
                    onClickCapture={onNameClick}/>
    )
}