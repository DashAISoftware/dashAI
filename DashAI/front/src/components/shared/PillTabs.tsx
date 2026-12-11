import { Tabs, type TabsProps } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import {
  SEGMENTED_TRACK_SPACING,
  segmentSx,
  segmentedTrackSx,
  selectedSegmentSx,
} from "../../styles/segmentedTrack";

export default function PillTabs({
  sx,
  variant = "scrollable",
  scrollButtons = "auto",
  ...props
}: TabsProps) {
  const theme = useTheme();

  return (
    <Tabs
      variant={variant}
      scrollButtons={scrollButtons}
      {...props}
      sx={[
        {
          width: "fit-content",
          maxWidth: "100%",
          minHeight: 0,
          ...segmentedTrackSx(theme),
          "& .MuiTabs-indicator": { display: "none" },
          "& .MuiTabs-flexContainer": SEGMENTED_TRACK_SPACING,
          "& .MuiTabs-scrollButtons": {
            width: 28,
            flexShrink: 0,
            color: "text.secondary",
            "&.Mui-disabled": { opacity: 0.3 },
          },
          "& .MuiTab-root": {
            ...segmentSx(theme),
            minHeight: 30,
            minWidth: 0,
            maxWidth: "none",
            px: 2.5,
            py: 0.75,
            lineHeight: 1.25,
            letterSpacing: "normal",
            textTransform: "none",
            whiteSpace: "nowrap",
            "&.Mui-selected": selectedSegmentSx(theme),
            "&.Mui-disabled": {
              color: "text.disabled",
              opacity: 0.6,
              cursor: "not-allowed",
            },
            "& .MuiTouchRipple-ripplePulsate": { display: "none" },
          },
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    />
  );
}
