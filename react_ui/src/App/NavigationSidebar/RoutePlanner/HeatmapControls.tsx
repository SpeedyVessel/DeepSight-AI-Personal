
import { FormControlLabel, Switch } from "@mui/material";

interface HeatmapControlsProps {
    showHeatIncidents: boolean;
    setShowHeatIncidents: (show: boolean) => void;
}

export function HeatmapControls({
    showHeatIncidents,
    setShowHeatIncidents,
}: HeatmapControlsProps) {
    return (
        <FormControlLabel
            control={
                <Switch
                    checked={showHeatIncidents}
                    onChange={(event) =>
                        setShowHeatIncidents(event.target.checked)
                    }
                />
            }
            label="Show heatmap"
        />
    );
}
