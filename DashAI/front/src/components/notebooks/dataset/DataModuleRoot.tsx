import type { ComponentType } from "react";
import { Box, ButtonBase, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import { iconTileSx } from "../../../styles/surfaces";

export interface DataRootOption {
  name: string;
  displayName: string;
  description: string;
  Icon: ComponentType<SvgIconProps>;
  dataTour?: string;
}

interface DataModuleRootProps {
  title: string;
  subtitle: string;
  options: DataRootOption[];
  onSelect: (name: string) => void;
}

export default function DataModuleRoot({
  title,
  subtitle,
  options,
  onSelect,
}: DataModuleRootProps) {
  const theme = useTheme();
  const tone = theme.palette.accent.amber;
  const { radius, motion } = theme.layout;

  return (
    <Box sx={{ px: 6, pt: 6, pb: 8, maxWidth: 980 }}>
      <Typography
        component="h1"
        sx={{ fontSize: 24, fontWeight: 700, letterSpacing: "-0.01em" }}
      >
        {title}
      </Typography>
      <Typography
        sx={{ color: "text.secondary", fontSize: 14, mt: 1.5, maxWidth: 760 }}
      >
        {subtitle}
      </Typography>
      <Box
        sx={{
          mt: 6,
          display: "grid",
          gridTemplateColumns: { xs: "1fr", md: "repeat(2, minmax(0, 1fr))" },
          gap: 4,
        }}
      >
        {options.map(({ name, displayName, description, Icon, dataTour }) => (
          <ButtonBase
            key={name}
            data-tour={dataTour}
            onClick={() => onSelect(name)}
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
              transition: `border-color ${motion.base} ${motion.easing}, transform ${motion.base} ${motion.easing}, box-shadow ${motion.base} ${motion.easing}`,
              "&:hover": {
                borderColor: alpha(theme.palette.primary.main, 0.5),
                transform: "translateY(-2px)",
                boxShadow: `0 12px 26px -16px ${alpha(
                  theme.palette.primary.dark,
                  theme.palette.mode === "dark" ? 0.9 : 0.45,
                )}`,
              },
              "&:hover .root-chevron": { color: "primary.main" },
              "&:focus-visible": {
                outline: `2px solid ${theme.palette.primary.main}`,
                outlineOffset: 2,
              },
            }}
          >
            <Box sx={iconTileSx(theme, tone, 42)}>
              <Icon sx={{ fontSize: 22 }} />
            </Box>
            <Box sx={{ minWidth: 0 }}>
              <Typography sx={{ fontSize: 16, fontWeight: 700 }}>
                {displayName}
              </Typography>
              <Typography
                sx={{ fontSize: 13.5, color: "text.secondary", mt: 0.5 }}
              >
                {description}
              </Typography>
            </Box>
            <ChevronRightIcon
              className="root-chevron"
              sx={{ color: "text.disabled" }}
            />
          </ButtonBase>
        ))}
      </Box>
    </Box>
  );
}
