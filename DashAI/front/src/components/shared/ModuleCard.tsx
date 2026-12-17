import type { ComponentType, ReactNode } from "react";
import { Box, ButtonBase, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import { iconTileSx } from "../../styles/surfaces";

interface ModuleCardProps {
  Icon: ComponentType<SvgIconProps>;
  iconColor: string;
  title: string;
  description?: string;
  meta?: ReactNode;
  active?: boolean;
  dataTour?: string;
  onClick: () => void;
  onMouseEnter?: () => void;
  onFocus?: () => void;
}

export default function ModuleCard({
  Icon,
  iconColor,
  title,
  description,
  meta,
  active = false,
  dataTour,
  onClick,
  onMouseEnter,
  onFocus,
}: ModuleCardProps) {
  const theme = useTheme();
  const { radius, motion } = theme.layout;
  const tone = theme.palette.primary.main;
  return (
    <ButtonBase
      data-tour={dataTour}
      onClick={onClick}
      onMouseEnter={onMouseEnter}
      onFocus={onFocus}
      sx={{
        display: "grid",
        gridTemplateColumns: "auto minmax(0, 1fr) auto",
        alignItems: "center",
        gap: 4,
        textAlign: "left",
        p: 5,
        borderRadius: `${radius.sheet - 2}px`,
        border: `1px solid ${
          active ? alpha(tone, 0.55) : theme.palette.ui.borderMed
        }`,
        bgcolor: active
          ? alpha(tone, theme.palette.mode === "dark" ? 0.08 : 0.035)
          : "background.paper",
        transition: `border-color ${motion.base} ${motion.easing}, transform ${motion.base} ${motion.easing}`,
        "&:hover": {
          transform: "translateY(-2px)",
          ...(!active && { borderColor: alpha(tone, 0.5) }),
        },
        "&:hover .module-card-chevron": { color: "primary.main" },
        "&:focus-visible": {
          outline: `2px solid ${tone}`,
          outlineOffset: 2,
        },
      }}
    >
      <Box sx={iconTileSx(theme, iconColor, 42)}>
        <Icon sx={{ fontSize: 22 }} />
      </Box>
      <Box sx={{ minWidth: 0 }}>
        <Typography variant="h5" component="p">
          {title}
        </Typography>
        {description && (
          <Typography
            variant="subtitle2"
            sx={{
              color: "text.secondary",
              mt: 0.5,
              display: "-webkit-box",
              WebkitLineClamp: 2,
              WebkitBoxOrient: "vertical",
              overflow: "hidden",
            }}
          >
            {description}
          </Typography>
        )}
        {meta && (
          <Box
            sx={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              columnGap: 3,
              rowGap: 1,
              mt: 2.5,
              typography: "caption",
              color: "text.secondary",
            }}
          >
            {meta}
          </Box>
        )}
      </Box>
      <ChevronRightIcon
        className="module-card-chevron"
        sx={{ color: "text.disabled" }}
      />
    </ButtonBase>
  );
}
