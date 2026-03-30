import { Typography, TypographyProps } from "@mui/material";
import { useCallback, useEffect, useRef, useState } from "react";

export type EditableTypographyProps = TypographyProps & {
    onChange: (newValue: string) => void;
}

export function EditableTypography(props: EditableTypographyProps) {
    const [contentEditable, setContentEditable] = useState(false);
    const nameRef = useRef<HTMLSpanElement>(null);
    const beforeBlurValue = useRef("");
    
    const onNameDoubleClick = useCallback((e: React.MouseEvent<HTMLSpanElement>) => {
        setContentEditable(true);
        beforeBlurValue.current = e.currentTarget.textContent ?? "";
    }, []);

    const onNameBlur = useCallback((e: React.FocusEvent<HTMLSpanElement>) => {
        setContentEditable(false);
        if(beforeBlurValue.current === e.currentTarget.textContent) return; // no change
        props.onChange(e.currentTarget.textContent ?? "");
    }, [props, props.onChange]);

    const onEnterPressed = useCallback((e: React.KeyboardEvent<HTMLSpanElement>) => {
        if(e.key === 'Enter') {
            e.currentTarget.blur();
        }
    }, []);

    useEffect(() => {
        if(contentEditable) {
            nameRef.current?.focus();
        }
    }, [contentEditable])

    return (
        <Typography title="Double-click to edit" {...props} onChange={undefined} ref={nameRef} contentEditable={contentEditable} onDoubleClick={onNameDoubleClick} onBlur={onNameBlur} onKeyUp={onEnterPressed}/>
    )
}