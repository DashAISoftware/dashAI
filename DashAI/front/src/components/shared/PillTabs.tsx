import { Tabs, type TabsProps } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";

export default function PillTabs({
  sx,
  variant = "scrollable",
  scrollButtons = "auto",
  ...props
}: TabsProps) {
  const theme = useTheme();
  const radius = theme.layout.radius.control;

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
          borderRadius: `${radius}px`,
          bgcolor: "background.box",
          border: `1px solid ${theme.palette.ui.borderMed}`,
          "& .MuiTabs-indicator": { display: "none" },
          "& .MuiTabs-flexContainer": { gap: 0.5, p: 0.5 },
          "& .MuiTabs-scrollButtons": {
            width: 28,
            flexShrink: 0,
            color: "text.secondary",
            "&.Mui-disabled": { opacity: 0.3 },
          },
          "& .MuiTab-root": {
            minHeight: 30,
            minWidth: 0,
            maxWidth: "none",
            px: 2.5,
            py: 0.75,
            borderRadius: `${radius - 2}px`,
            fontSize: 12.5,
            fontWeight: 600,
            lineHeight: 1.25,
            letterSpacing: "normal",
            textTransform: "none",
            whiteSpace: "nowrap",
            color: "text.secondary",
            "&.Mui-selected": {
              color: "primary.main",
              bgcolor: "background.paper",
              boxShadow: `0 1px 2px ${alpha(theme.palette.common.black, 0.12)}`,
            },
            "&.Mui-disabled": {
              color: "text.disabled",
              opacity: 0.6,
              cursor: "not-allowed",
            },
            "&.Mui-focusVisible": {
              outline: `2px solid ${theme.palette.primary.main}`,
            },
            "& .MuiTouchRipple-ripplePulsate": { display: "none" },
          },
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    />
  );
}
