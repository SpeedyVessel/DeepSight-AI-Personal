import { Help } from "@mui/icons-material";
import { Fab } from "@mui/material";

// Simple FAB to open the onboarding message. Uses browser events to communicate to the OnboardingSnackbar.
export function OnboardingFAB() {
    return (
        <Fab sx={{left: '16px', bottom: '16px', position: "absolute", zIndex: 1}} onClick={() => window.dispatchEvent(new Event('requestOnboardingOpen'))} title="Help">
            <Help/>
        </Fab>
    )
}