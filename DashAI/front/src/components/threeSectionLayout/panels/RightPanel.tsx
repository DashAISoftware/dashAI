import type { ReactNode } from "react";
import { Box, IconButton } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { ChevronLeft, ChevronRight } from "@mui/icons-material";
import { useThreePanelLayoutValue } from "./layoutValue";
import { panelToggleSx, resizeHandleSx } from "./toggleSx";
import { useSheetLayout } from "../../layout/sheetLayout";
import SheetFrame from "../panelContainers/SheetFrame";

interface RightPanelProps {
  toggleButtonTop?: string;
  children?: ReactNode;
  "data-tour"?: string;
}

export default function RightPanel({
  toggleButtonTop = "50%",
  children,
  "data-tour": dataTour,
}: RightPanelProps) {
  const theme = useTheme();
  const sheets = useSheetLayout();
  const {
    rightBarVisible,
    rightBarWidth,
    isTogglingRight,
    bindRightResize,
    handleToggleRight,
  } = useThreePanelLayoutValue();

  return (
    <>
      <IconButton
        onClick={handleToggleRight}
        size="small"
        sx={[
          panelToggleSx(theme, isTogglingRight, "right"),
          {
            right: rightBarVisible ? `calc(${rightBarWidth}% - 9px)` : 8,
            top: toggleButtonTop,
          },
        ]}
      >
        {rightBarVisible ? (
          <ChevronRight fontSize="small" />
        ) : (
          <ChevronLeft fontSize="small" />
        )}
      </IconButton>
      <Box
        width={rightBarVisible ? `${rightBarWidth}%` : "0%"}
        position="relative"
        sx={{
          transition: isTogglingRight
            ? "width 0.3s cubic-bezier(0.4, 0, 0.2, 1), margin 0.3s cubic-bezier(0.4, 0, 0.2, 1), opacity 0.3s ease"
            : "none",
          opacity: rightBarVisible ? 1 : 0,
          overflow: "hidden",
          flexShrink: 0,
        }}
        data-tour={dataTour}
      >
        {rightBarVisible && (
          <Box {...bindRightResize} sx={resizeHandleSx("left")} />
        )}
        <Box
          width="100%"
          height="100%"
          sx={{ display: rightBarVisible ? "block" : "none" }}
        >
          {sheets ? <SheetFrame side="right">{children}</SheetFrame> : children}
        </Box>
      </Box>
    </>
  );
}
