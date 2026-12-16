import {
  useState,
  type ComponentType,
  type DragEvent,
  type FocusEvent,
  type KeyboardEvent,
  type MouseEvent,
  type ReactNode,
} from "react";
import { Box, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import HoverModelInfo from "./HoverModelInfo";
import { ModelIcon as ModelIconView } from "./ModelIcon";
import { setCustomDragImage } from "../../../utils/dragImage";

export interface ListedComponent {
  name: string;
  display_name?: string | null;
  color?: string;
  metadata?: {
    icon?: string;
    color?: string;
    [key: string]: unknown;
  } | null;
  [key: string]: unknown;
}

const ModelIcon = ModelIconView as unknown as ComponentType<{
  iconName?: string;
  color?: string;
}>;

interface ModelListItemProps {
  model: ListedComponent;
  disabled?: boolean;
  draggable?: boolean;
  dragType?: string;
  dragPayload?: unknown;
  onClick?: (event: MouseEvent | KeyboardEvent) => void;
  onDisabledClick?: (event: MouseEvent | KeyboardEvent) => void;
  action?: ReactNode;
  secondary?: ReactNode;
  "data-tour"?: string;
}

export default function ModelListItem({
  model,
  disabled = false,
  draggable = true,
  dragType = "application/x-dashai-model",
  dragPayload,
  onClick,
  onDisabledClick,
  action = null,
  secondary = null,
  "data-tour": dataTour,
}: ModelListItemProps) {
  const theme = useTheme();
  const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null);
  const tone =
    model.color || model.metadata?.color || theme.palette.primary.main;
  const label = model.display_name || model.name;
  const clickable = Boolean(onClick || onDisabledClick);
  const canDrag = !disabled && draggable;

  const activate = (event: MouseEvent | KeyboardEvent) => {
    setAnchorEl(null);
    if (disabled) {
      onDisabledClick?.(event);
      return;
    }
    onClick?.(event);
  };

  return (
    <>
      <Box
        component="li"
        role={clickable ? "button" : undefined}
        tabIndex={clickable ? 0 : undefined}
        aria-disabled={disabled || undefined}
        aria-label={label}
        data-tour={dataTour}
        draggable={canDrag}
        onDragStart={
          canDrag
            ? (event: DragEvent<HTMLLIElement>) => {
                event.dataTransfer.setData(
                  dragType,
                  JSON.stringify(dragPayload ?? model),
                );
                event.dataTransfer.effectAllowed = "copy";
                setCustomDragImage(event);
              }
            : undefined
        }
        onMouseEnter={(event: MouseEvent<HTMLLIElement>) =>
          setAnchorEl(event.currentTarget)
        }
        onMouseLeave={() => setAnchorEl(null)}
        onFocus={(event: FocusEvent<HTMLLIElement>) => {
          if (
            event.target === event.currentTarget &&
            event.currentTarget.matches(":focus-visible")
          ) {
            setAnchorEl(event.currentTarget);
          }
        }}
        onBlur={() => setAnchorEl(null)}
        onClick={activate}
        onKeyDown={(event: KeyboardEvent<HTMLLIElement>) => {
          if (event.target !== event.currentTarget) return;
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            activate(event);
          }
        }}
        sx={{
          position: "relative",
          display: "flex",
          alignItems: "center",
          gap: 2.5,
          minWidth: 0,
          minHeight: 40,
          px: 2,
          py: 1,
          borderRadius: `${theme.layout.radius.control}px`,
          border: "1px solid transparent",
          cursor: clickable ? (canDrag ? "grab" : "pointer") : "default",
          outline: "none",
          listStyle: "none",
          transition: `background-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}, border-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
          backgroundImage: disabled
            ? `repeating-linear-gradient(45deg, transparent, transparent 7px, ${alpha(
                theme.palette.text.primary,
                0.04,
              )} 7px, ${alpha(theme.palette.text.primary, 0.04)} 14px)`
            : "none",
          "&:hover": {
            bgcolor: theme.palette.action.hover,
            borderColor: disabled ? undefined : alpha(tone, 0.35),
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
            gap: 2.5,
            flex: 1,
            minWidth: 0,
            opacity: disabled ? 0.55 : 1,
            filter: disabled ? "grayscale(0.6)" : "none",
          }}
        >
          <Box
            sx={{
              width: 28,
              height: 28,
              flexShrink: 0,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              borderRadius: "7px",
              bgcolor: alpha(tone, theme.palette.mode === "dark" ? 0.2 : 0.12),
              "& svg": { fontSize: "17px !important" },
            }}
          >
            <ModelIcon
              iconName={model.metadata?.icon || "Science"}
              color={tone}
            />
          </Box>
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography
              variant="subtitle2"
              noWrap
              sx={{ fontWeight: 500, lineHeight: 1.35 }}
            >
              {label}
            </Typography>
            {secondary && (
              <Typography
                variant="body2"
                noWrap
                sx={{
                  color: "text.secondary",
                  lineHeight: 1.3,
                }}
              >
                {secondary}
              </Typography>
            )}
          </Box>
        </Box>
        {action && (
          <Box
            draggable={false}
            sx={{ flexShrink: 0, display: "flex", alignItems: "center" }}
          >
            {action}
          </Box>
        )}
      </Box>
      <HoverModelInfo
        anchorEl={anchorEl}
        hoveredModel={anchorEl ? model : null}
        handleMouseLeave={() => setAnchorEl(null)}
      />
    </>
  );
}
