import { Box, ButtonBase } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";

interface KindPillProps {
  label: string;
  count?: number;
  selected: boolean;
  color?: string;
  onClick: () => void;
}

export default function KindPill({
  label,
  count,
  selected,
  color,
  onClick,
}: KindPillProps) {
  const theme = useTheme();
  const accent = color || theme.palette.primary.main;
  return (
    <ButtonBase
      onClick={onClick}
      aria-pressed={selected}
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 1.25,
        height: 26,
        px: 2.5,
        borderRadius: `${theme.layout.radius.pill}px`,
        border: `1px solid ${selected ? accent : theme.palette.ui.borderMed}`,
        bgcolor: selected ? alpha(accent, 0.12) : "background.paper",
        color: selected ? "text.primary" : "text.secondary",
        fontSize: 12.5,
        fontWeight: 600,
        transition: `background-color ${theme.layout.motion.fast}, border-color ${theme.layout.motion.fast}`,
        "&:hover": { borderColor: accent },
        "&.Mui-focusVisible": {
          outline: `2px solid ${theme.palette.primary.main}`,
          outlineOffset: 2,
        },
      }}
    >
      {color && (
        <Box
          component="span"
          sx={{
            width: 7,
            height: 7,
            borderRadius: "50%",
            bgcolor: color,
            flexShrink: 0,
          }}
        />
      )}
      {label}
      {count != null && (
        <Box
          component="span"
          sx={{
            fontFamily: '"Geist Mono", monospace',
            fontSize: 11,
            opacity: 0.8,
            fontVariantNumeric: "tabular-nums",
          }}
        >
          {count}
        </Box>
      )}
    </ButtonBase>
  );
}
