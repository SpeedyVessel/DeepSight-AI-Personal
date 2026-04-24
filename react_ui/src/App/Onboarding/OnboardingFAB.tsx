import { Help } from "@mui/icons-material";
import { Fab } from "@mui/material";

export function OnboardingFAB() {
    return (
        <Fab sx={{left: '16px', bottom: '16px', position: "absolute"}} onClick={() => window.dispatchEvent(new Event('requestOnboardingOpen'))} title="Help">
            <Help/>
        </Fab>
    )
}