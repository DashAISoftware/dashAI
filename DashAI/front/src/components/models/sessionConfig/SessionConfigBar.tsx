import type { ComponentType, ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import RightBarHeader from "../../threeSectionLayout/panelContainers/RightBarHeader";
import SectionHeader from "../../threeSectionLayout/SectionHeader";

interface SessionConfigBarProps {
  title: string;
  Icon: ComponentType<SvgIconProps>;
  children: ReactNode;
  footer?: ReactNode;
  actions?: ReactNode;
}

export default function SessionConfigBar({
  title,
  Icon,
  children,
  footer,
  actions,
}: SessionConfigBarProps) {
  const theme = useTheme();
  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        height: "100%",
        minHeight: 0,
        width: "100%",
        overflow: "hidden",
      }}
    >
      <RightBarHeader title={title} Icon={Icon} actions={actions} />
      <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", py: 2 }}>
        {children}
      </Box>
      {footer && (
        <Box
          sx={{
            flexShrink: 0,
            px: 4,
            py: 2,
            borderTop: `1px solid ${theme.palette.divider}`,
          }}
        >
          {footer}
        </Box>
      )}
    </Box>
  );
}

export function ConfigSection({
  label,
  count,
  children,
  dataTour,
}: {
  label: string;
  count?: number;
  children: ReactNode;
  dataTour?: string;
}) {
  return (
    <Box component="section" data-tour={dataTour} sx={{ pb: 3 }}>
      <SectionHeader label={label} count={count} />
      <Box sx={{ px: 4, pt: 0.5 }}>{children}</Box>
    </Box>
  );
}

export function ConfigHint({ children }: { children: ReactNode }) {
  return (
    <Typography
      sx={{ fontSize: 12, lineHeight: 1.45, color: "text.secondary", mt: 1.5 }}
    >
      {children}
    </Typography>
  );
}

export function ConfigEmpty({ children }: { children: ReactNode }) {
  return (
    <Box
      sx={{
        height: "100%",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        px: 6,
      }}
    >
      <Typography
        sx={{ fontSize: 13, color: "text.secondary", textAlign: "center" }}
      >
        {children}
      </Typography>
    </Box>
  );
}
