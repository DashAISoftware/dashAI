import { useEffect, useId, useRef, type ReactNode } from "react";
import { Box, Popper } from "@mui/material";
import { useTheme, type Theme } from "@mui/material/styles";
import { floatingPanelSx as floatingPanelSxJs } from "../../styles/surfaces";

const floatingPanelSx = floatingPanelSxJs as unknown as (
  theme: Theme,
) => Record<string, unknown>;

const POPPER_MODIFIERS = [
  { name: "offset", options: { offset: [0, 8] } },
  { name: "preventOverflow", options: { padding: 16 } },
];

interface HoverCardProps {
  anchorEl: HTMLElement | null;
  onClose: () => void;
  children: ReactNode;
}

export default function HoverCard({
  anchorEl,
  onClose,
  children,
}: HoverCardProps) {
  const theme = useTheme();
  const id = useId();
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  });

  useEffect(() => {
    if (!anchorEl) return undefined;
    anchorEl.setAttribute("aria-describedby", id);
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onCloseRef.current();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      anchorEl.removeAttribute("aria-describedby");
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [anchorEl, id]);

  return (
    <Popper
      open={Boolean(anchorEl)}
      anchorEl={anchorEl}
      placement="left"
      modifiers={POPPER_MODIFIERS}
      sx={{ zIndex: theme.zIndex.tooltip, pointerEvents: "none" }}
    >
      <Box
        id={id}
        role="tooltip"
        sx={{
          ...floatingPanelSx(theme),
          width: 320,
          maxWidth: "calc(100vw - 32px)",
          overflow: "hidden",
        }}
      >
        {children}
      </Box>
    </Popper>
  );
}
