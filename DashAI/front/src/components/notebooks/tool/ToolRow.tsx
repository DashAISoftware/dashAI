import { memo, useState, type ComponentType, type DragEvent } from "react";
import { Box, Stack, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import KeyIcon from "@mui/icons-material/VpnKeyOutlined";
import { useTranslation } from "react-i18next";
import { CategoryIcon as CategoryIconView } from "./CategoryIcon";
import ModelDownloadStatusIconView from "../../models/model/ModelDownloadStatusIcon";
import { useToolGate as useToolGateJs } from "./useToolGate";
import { getToolTourAttribute } from "./toolTourTarget";
import { setCustomDragImage } from "../../../utils/dragImage";
import useHoverIntent from "../../shared/useHoverIntent";

export interface NotebookTool {
  name: string;
  display_name?: string;
  description?: string;
  type?: string;
  disabled?: boolean;
  tooltip?: string;
  validColumns?: unknown[];
  metadata: {
    category?: string;
    color?: string;
    icon?: string;
    short_description?: string;
    requires_download?: boolean;
    [key: string]: unknown;
  };
  [key: string]: unknown;
}

interface ToolGate {
  locked: boolean;
  requiresDownload: boolean;
  requiredPlatforms: string;
  blocked: boolean;
  gated: boolean;
  resolve: (handlers: {
    onUse?: () => void;
    onDownload?: () => void;
    onNeedsCredentials?: () => void;
  }) => void;
}

export interface ToolHandlers {
  onUse: (tool: NotebookTool) => void;
  onDownload: (tool: NotebookTool) => void;
  onNeedsCredentials: () => void;
  onHover: (anchor: HTMLElement | null, tool: NotebookTool | null) => void;
}

const useToolGate = useToolGateJs as unknown as (
  tool: NotebookTool,
) => ToolGate;

const CategoryIcon = CategoryIconView as unknown as ComponentType<{
  icon?: string;
  color?: string;
}>;

const ModelDownloadStatusIcon =
  ModelDownloadStatusIconView as unknown as ComponentType<{
    model: NotebookTool;
    disabled?: boolean;
  }>;

interface ToolRowProps {
  tool: NotebookTool;
  variant: "list" | "grid";
  handlers: ToolHandlers;
}

function ToolRow({ tool, variant, handlers }: ToolRowProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common", "credentials"]);
  const gate = useToolGate(tool);
  const disabled = Boolean(tool.disabled);
  const tone = tool.metadata?.color || theme.palette.primary.main;
  const label = tool.display_name || tool.name;
  const grid = variant === "grid";
  const [tipOpen, setTipOpen] = useState(false);
  const hover = useHoverIntent((anchor) => {
    const shown = disabled ? null : anchor;
    handlers.onHover(shown, shown ? tool : null);
    setTipOpen(Boolean(anchor) && disabled);
  });

  const activate = () => {
    hover.close();
    gate.resolve({
      onUse: () => handlers.onUse(tool),
      onDownload: () => handlers.onDownload(tool),
      onNeedsCredentials: handlers.onNeedsCredentials,
    });
  };

  const status =
    gate.locked || gate.requiresDownload ? (
      <Stack
        direction="row"
        spacing={0.5}
        alignItems="center"
        draggable={false}
        sx={{ flexShrink: 0 }}
      >
        {gate.locked && (
          <Tooltip
            title={t("credentials:requiredTooltip", {
              platform: gate.requiredPlatforms,
            })}
          >
            <KeyIcon sx={{ fontSize: 16 }} color="warning" />
          </Tooltip>
        )}
        {gate.requiresDownload && (
          <ModelDownloadStatusIcon model={tool} disabled={gate.locked} />
        )}
      </Stack>
    ) : null;

  const row = (
    <Box
      component="li"
      role="button"
      tabIndex={0}
      aria-disabled={gate.blocked || undefined}
      aria-label={label}
      data-tour={getToolTourAttribute(tool)}
      draggable={!gate.blocked}
      onDragStart={
        gate.blocked
          ? undefined
          : (event: DragEvent<HTMLLIElement>) => {
              event.dataTransfer.setData(
                "application/x-dashai-tool",
                JSON.stringify(tool),
              );
              event.dataTransfer.effectAllowed = "copy";
              setCustomDragImage(event);
            }
      }
      onClick={activate}
      onKeyDown={(event) => {
        if (event.target !== event.currentTarget) return;
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          activate();
        }
      }}
      onPointerMove={hover.onPointerMove}
      onPointerLeave={hover.onPointerLeave}
      onPointerDown={hover.dismiss}
      onFocus={hover.onFocus}
      onBlur={hover.onBlur}
      sx={{
        position: "relative",
        display: "flex",
        flexDirection: grid ? "column" : "row",
        alignItems: grid ? "flex-start" : "center",
        gap: grid ? 1.5 : 2,
        minWidth: 0,
        minHeight: grid ? 72 : 36,
        px: grid ? 2.5 : 2,
        py: grid ? 2.5 : 1,
        borderRadius: `${theme.layout.radius.control}px`,
        border: grid
          ? `1px solid ${theme.palette.ui.borderMed}`
          : "1px solid transparent",
        cursor: gate.blocked
          ? gate.gated
            ? "pointer"
            : "not-allowed"
          : "grab",
        outline: "none",
        transition: `background-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
        backgroundImage: gate.blocked
          ? `repeating-linear-gradient(45deg, transparent, transparent 7px, ${alpha(
              theme.palette.text.primary,
              0.04,
            )} 7px, ${alpha(theme.palette.text.primary, 0.04)} 14px)`
          : "none",
        "&:hover": {
          bgcolor: disabled ? undefined : theme.palette.action.hover,
          borderColor: grid && !disabled ? alpha(tone, 0.6) : undefined,
        },
        "&:focus-visible": {
          boxShadow: `inset 0 0 0 2px ${theme.palette.primary.main}`,
        },
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 2,
          flex: grid ? "none" : 1,
          width: grid ? "100%" : "auto",
          minWidth: 0,
          opacity: gate.blocked ? 0.5 : 1,
          filter: gate.blocked ? "grayscale(0.6)" : "none",
        }}
      >
        <Box
          sx={{
            width: 24,
            height: 24,
            flexShrink: 0,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            borderRadius: "6px",
            bgcolor: alpha(tone, theme.palette.mode === "dark" ? 0.2 : 0.12),
            "& svg": { fontSize: "15px !important" },
          }}
        >
          <CategoryIcon icon={tool.metadata?.icon} color={tone} />
        </Box>
        <Typography
          variant="subtitle2"
          noWrap
          sx={{ flex: 1, minWidth: 0, fontWeight: 500 }}
        >
          {label}
        </Typography>
        {!grid && status}
      </Box>
      {grid && (
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 1,
            width: "100%",
            minWidth: 0,
          }}
        >
          <Typography
            variant="body2"
            noWrap
            sx={{
              flex: 1,
              minWidth: 0,
              color: "text.secondary",
            }}
          >
            {tool.metadata?.category ?? t("common:other")}
          </Typography>
          {status}
        </Box>
      )}
    </Box>
  );

  if (disabled && tool.tooltip) {
    return (
      <Tooltip
        title={
          <Box component="span" sx={{ whiteSpace: "pre-line" }}>
            {tool.tooltip}
          </Box>
        }
        placement="left"
        arrow
        open={tipOpen}
        disableHoverListener
        disableFocusListener
        disableTouchListener
      >
        {row}
      </Tooltip>
    );
  }
  return row;
}

export default memo(ToolRow);
