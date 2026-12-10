import type { ComponentType, ReactNode } from "react";
import { Box, Tooltip, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import { iconTileSx } from "../../styles/surfaces";

export interface SpecCellData {
  key: string;
  label: string;
  value: ReactNode;
  mono?: boolean;
  wide?: boolean;
  color?: string;
  tooltip?: string;
  truncate?: boolean;
}

interface SpecSheetProps {
  title: string;
  Icon: ComponentType<SvgIconProps>;
  iconColor: string;
  cells?: SpecCellData[];
  status?: ReactNode;
  actions?: ReactNode;
  minCellWidth?: number;
}

export function SpecCell({
  label,
  value,
  mono,
  wide,
  color,
  tooltip,
  truncate,
}: Omit<SpecCellData, "key">) {
  const theme = useTheme();
  const hint =
    tooltip ?? (truncate && typeof value === "string" ? value : undefined);
  const content = (
    <Typography
      component="div"
      noWrap={truncate}
      sx={{
        mt: 0.5,
        fontSize: 13.5,
        fontWeight: 600,
        lineHeight: 1.35,
        color: color ?? "text.primary",
        fontFamily: mono ? '"Geist Mono", monospace' : undefined,
        wordBreak: wide ? "break-all" : "normal",
      }}
    >
      {value}
    </Typography>
  );
  return (
    <Box
      sx={{
        px: 4,
        py: 2.5,
        minWidth: 0,
        gridColumn: wide ? "1 / -1" : "auto",
        borderTop: `1px solid ${theme.palette.divider}`,
      }}
    >
      <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
        {label}
      </Typography>
      {hint ? (
        <Tooltip title={hint} arrow placement="bottom-start">
          <Box
            component="span"
            sx={{ display: "block", maxWidth: "100%", width: "fit-content" }}
          >
            {content}
          </Box>
        </Tooltip>
      ) : (
        content
      )}
    </Box>
  );
}

export function SpecStatus({ label, tone }: { label: string; tone: string }) {
  return (
    <Box sx={{ display: "inline-flex", alignItems: "center", gap: 1.5 }}>
      <Box sx={{ width: 7, height: 7, borderRadius: "50%", bgcolor: tone }} />
      <Typography sx={{ fontSize: 12.5, color: "text.secondary" }}>
        {label}
      </Typography>
    </Box>
  );
}

export default function SpecSheet({
  title,
  Icon,
  iconColor,
  cells = [],
  status,
  actions,
  minCellWidth = 150,
}: SpecSheetProps) {
  const theme = useTheme();
  const visibleCells = cells.filter(
    (cell) => cell.value != null && cell.value !== "",
  );
  return (
    <Box
      component="section"
      aria-label={title}
      sx={{
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.sheet - 2}px`,
        overflow: "hidden",
        bgcolor: "background.paper",
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 3,
          flexWrap: "wrap",
          px: 4,
          py: 3.5,
        }}
      >
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 3,
            flex: "1 1 auto",
            minWidth: 0,
            maxWidth: "100%",
          }}
        >
          <Box sx={iconTileSx(theme, iconColor, 40)}>
            <Icon sx={{ fontSize: 21 }} />
          </Box>
          <Box sx={{ minWidth: 0 }}>
            <Typography
              component="h1"
              noWrap
              sx={{ fontSize: 20, fontWeight: 700, letterSpacing: "-0.01em" }}
            >
              {title}
            </Typography>
            {status && <Box sx={{ mt: 0.5 }}>{status}</Box>}
          </Box>
        </Box>
        {actions && (
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              flexWrap: "wrap",
              justifyContent: "flex-end",
              gap: 2,
              ml: "auto",
            }}
          >
            {actions}
          </Box>
        )}
      </Box>
      {visibleCells.length > 0 && (
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: `repeat(auto-fit, minmax(${minCellWidth}px, 1fr))`,
          }}
        >
          {visibleCells.map(({ key, ...cell }) => (
            <SpecCell key={key} {...cell} />
          ))}
        </Box>
      )}
    </Box>
  );
}
