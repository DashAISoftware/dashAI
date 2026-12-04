import { useState, type ReactNode } from "react";
import { Box, Collapse, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ExpandMoreRoundedIcon from "@mui/icons-material/ExpandMoreRounded";
import { SpecCell, type SpecCellData } from "../../shared/SpecSheet";

const MONO = '"Geist Mono", monospace';

interface NestedComponent {
  component: string;
  params: Record<string, unknown>;
}

function unwrapToLeaf(value: unknown): unknown {
  if (typeof value !== "object" || value === null) return value;
  const record = value as Record<string, unknown>;
  if ("properties" in record) return unwrapToLeaf(record.properties);
  if ("component" in record && "params" in record) {
    const entries = Object.entries(
      (record.params ?? {}) as Record<string, unknown>,
    );
    if (entries.length === 1) {
      const inner = entries[0][1] as Record<string, unknown> | null;
      if (
        inner &&
        typeof inner === "object" &&
        "component" in inner &&
        "params" in inner
      ) {
        return unwrapToLeaf(inner);
      }
    }
  }
  return value;
}

export function asNestedComponent(value: unknown): NestedComponent | null {
  if (typeof value !== "object" || value === null) return null;
  if ("fixed_value" in value) return null;
  const leaf = unwrapToLeaf(value) as Record<string, unknown> | null;
  if (
    leaf &&
    typeof leaf === "object" &&
    "component" in leaf &&
    "params" in leaf
  ) {
    return {
      component: String(leaf.component),
      params: (leaf.params ?? {}) as Record<string, unknown>,
    };
  }
  return null;
}

export function formatParamValue(value: unknown): string {
  if (typeof value !== "object" || value === null) return String(value);
  if ("fixed_value" in (value as Record<string, unknown>)) {
    return String((value as Record<string, unknown>).fixed_value);
  }
  return JSON.stringify(value);
}

function NestedParams({
  label,
  nested,
}: {
  label: string;
  nested: NestedComponent;
}) {
  const theme = useTheme();
  const [open, setOpen] = useState(false);
  return (
    <Box
      sx={{
        gridColumn: "1 / -1",
        borderTop: `1px solid ${theme.palette.divider}`,
      }}
    >
      <Box
        component="button"
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        sx={{
          width: "100%",
          display: "flex",
          alignItems: "center",
          gap: 2,
          px: 4,
          py: 2.5,
          border: "none",
          background: "none",
          color: "inherit",
          font: "inherit",
          textAlign: "left",
          cursor: "pointer",
          "&:hover": { bgcolor: "action.hover" },
          "&:focus-visible": {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: -2,
          },
        }}
      >
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
            {label}
          </Typography>
          <Typography
            sx={{ mt: 0.5, fontSize: 13.5, fontWeight: 600, fontFamily: MONO }}
            noWrap
          >
            {nested.component}
          </Typography>
        </Box>
        <ExpandMoreRoundedIcon
          sx={{
            fontSize: 20,
            color: "text.secondary",
            transform: open ? "rotate(180deg)" : "none",
            transition: "transform 0.2s",
          }}
        />
      </Box>
      <Collapse in={open} unmountOnExit>
        <Box sx={{ px: 3, pb: 3 }}>
          <ParamGrid
            params={nested.params}
            label={(key) => key}
            minCellWidth={120}
          />
        </Box>
      </Collapse>
    </Box>
  );
}

interface InfoGridProps {
  cells: SpecCellData[];
  minCellWidth?: number;
  children?: ReactNode;
}

export function InfoGrid({
  cells,
  minCellWidth = 150,
  children,
}: InfoGridProps) {
  const theme = useTheme();
  const visible = cells.filter(
    (cell) => cell.value != null && cell.value !== "",
  );
  return (
    <Box
      sx={{
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        overflow: "hidden",
        bgcolor: "background.paper",
      }}
    >
      <Box
        sx={{
          mt: "-1px",
          display: "grid",
          gridTemplateColumns: `repeat(auto-fill, minmax(${minCellWidth}px, 1fr))`,
        }}
      >
        {visible.map(({ key, ...cell }) => (
          <SpecCell key={key} {...cell} />
        ))}
        {children}
      </Box>
    </Box>
  );
}

interface ParamGridProps {
  params: Record<string, unknown>;
  label: (key: string) => string;
  shown?: (key: string, value: unknown) => string;
  minCellWidth?: number;
}

export function ParamGrid({
  params,
  label,
  shown,
  minCellWidth = 150,
}: ParamGridProps) {
  const entries = Object.entries(params);
  const flat = entries.filter(([, value]) => !asNestedComponent(value));
  const nested = entries.filter(([, value]) => asNestedComponent(value));
  return (
    <InfoGrid
      minCellWidth={minCellWidth}
      cells={flat.map(([key, value]) => ({
        key,
        label: label(key),
        value: shown ? shown(key, value) : formatParamValue(value),
        mono: true,
        truncate: true,
      }))}
    >
      {nested.map(([key, value]) => (
        <NestedParams
          key={key}
          label={label(key)}
          nested={asNestedComponent(value) as NestedComponent}
        />
      ))}
    </InfoGrid>
  );
}

export function InfoHeading({ children }: { children: ReactNode }) {
  const theme = useTheme();
  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 2,
        minHeight: 28,
        mb: 1.5,
      }}
    >
      <Box
        aria-hidden
        sx={{
          width: 14,
          height: 4,
          flexShrink: 0,
          borderRadius: "1px",
          bgcolor: "primary.main",
          transform: `skewY(${theme.layout.dash.slope})`,
        }}
      />
      <Typography
        variant="sectionLabel"
        component="h3"
        color="text.secondary"
        noWrap
      >
        {children}
      </Typography>
    </Box>
  );
}
