import type { ReactNode } from "react";
import { Box, ButtonBase, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import CheckRoundedIcon from "@mui/icons-material/CheckRounded";
import FactLine from "./FactLine";

interface PickRowProps {
  title: ReactNode;
  facts?: ReactNode[];
  description?: ReactNode;
  leading?: ReactNode;
  badge?: string | null;
  selected: boolean;
  disabled?: boolean;
  onToggle: () => void;
}

export default function PickRow({
  title,
  facts = [],
  description,
  leading,
  badge,
  selected,
  disabled = false,
  onToggle,
}: PickRowProps) {
  const theme = useTheme();
  const accent = theme.palette.primary.main;
  const motion = `${theme.layout.motion.fast} ${theme.layout.motion.easing}`;

  return (
    <ButtonBase
      role="checkbox"
      aria-checked={selected}
      disabled={disabled}
      onClick={onToggle}
      sx={{
        width: "100%",
        display: "flex",
        alignItems: description ? "flex-start" : "center",
        justifyContent: "flex-start",
        gap: 3,
        px: 3,
        py: 2.5,
        textAlign: "left",
        borderRadius: `${theme.layout.radius.surface}px`,
        border: `1px solid ${
          selected ? alpha(accent, 0.55) : theme.palette.ui.borderMed
        }`,
        bgcolor: selected ? alpha(accent, 0.06) : "background.paper",
        transition: `border-color ${motion}, background-color ${motion}`,
        "&:hover": {
          borderColor: selected ? accent : theme.palette.text.disabled,
        },
        "&.Mui-focusVisible": {
          outline: `2px solid ${accent}`,
          outlineOffset: -2,
        },
        "&.Mui-disabled": { opacity: 0.5 },
      }}
    >
      <Box
        aria-hidden
        sx={{
          width: 18,
          height: 18,
          mt: description ? 0.25 : 0,
          flexShrink: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          borderRadius: "5px",
          border: `1.5px solid ${
            selected ? accent : theme.palette.text.disabled
          }`,
          bgcolor: selected ? accent : "transparent",
          color: theme.palette.primary.contrastText,
        }}
      >
        {selected && <CheckRoundedIcon sx={{ fontSize: 14 }} />}
      </Box>
      {leading}
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Typography
          variant="subtitle1"
          component="div"
          sx={{
            fontWeight: 600,
            lineHeight: 1.35,
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
          }}
        >
          {title}
        </Typography>
        {facts.length > 0 && (
          <Box
            sx={{
              mt: 0.25,
              "& .MuiTypography-root": { fontSize: "body2.fontSize" },
            }}
          >
            <FactLine items={facts} />
          </Box>
        )}
        {description && (
          <Typography
            variant="body2"
            component="div"
            sx={{
              mt: 0.5,
              lineHeight: 1.45,
              color: "text.secondary",
            }}
          >
            {description}
          </Typography>
        )}
      </Box>
      {badge && (
        <Box
          component="span"
          sx={{
            flexShrink: 0,
            px: 1.75,
            height: 22,
            display: "inline-flex",
            alignItems: "center",
            borderRadius: "6px",
            fontSize: "body2.fontSize",
            fontWeight: 600,
            color: "primary.main",
            bgcolor: alpha(accent, 0.1),
            border: `1px solid ${alpha(accent, 0.3)}`,
          }}
        >
          {badge}
        </Box>
      )}
    </ButtonBase>
  );
}
