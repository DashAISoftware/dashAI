import type { ComponentType } from "react";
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
  dataTour?: string;
  onClick: () => void;
}

export default function ModuleCard({
  Icon,
  iconColor,
  title,
  description,
  dataTour,
  onClick,
}: ModuleCardProps) {
  const theme = useTheme();
  const { radius, motion } = theme.layout;
  return (
    <ButtonBase
      data-tour={dataTour}
      onClick={onClick}
      sx={{
        display: "grid",
        gridTemplateColumns: "auto minmax(0, 1fr) auto",
        alignItems: "center",
        gap: 4,
        textAlign: "left",
        p: 5,
        borderRadius: `${radius.sheet - 2}px`,
        border: `1px solid ${theme.palette.ui.borderMed}`,
        bgcolor: "background.paper",
        transition: `border-color ${motion.base} ${motion.easing}, transform ${motion.base} ${motion.easing}`,
        "&:hover": {
          borderColor: alpha(theme.palette.primary.main, 0.5),
          transform: "translateY(-2px)",
        },
        "&:hover .module-card-chevron": { color: "primary.main" },
        "&:focus-visible": {
          outline: `2px solid ${theme.palette.primary.main}`,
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
            sx={{ color: "text.secondary", mt: 0.5 }}
          >
            {description}
          </Typography>
        )}
      </Box>
      <ChevronRightIcon
        className="module-card-chevron"
        sx={{ color: "text.disabled" }}
      />
    </ButtonBase>
  );
}
