import type { ReactNode } from "react";
import { Box, IconButton } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { ChevronLeft, ChevronRight } from "@mui/icons-material";
import { useThreePanelLayoutValue } from "./layoutValue";
import { panelToggleSx, resizeHandleSx } from "./toggleSx";
import { useSheetLayout } from "../../layout/sheetLayout";
import SheetFrame from "../panelContainers/SheetFrame";

interface LeftPanelProps {
  children?: ReactNode;
  "data-tour"?: string;
}

export default function LeftPanel({
  children,
  "data-tour": dataTour,
}: LeftPanelProps) {
  const theme = useTheme();
  const sheets = useSheetLayout();
  const {
    leftBarVisible,
    leftBarWidth,
    isTogglingLeft,
    bindLeftResize,
    handleToggleLeft,
  } = useThreePanelLayoutValue();

  return (
    <>
      <IconButton
        onClick={handleToggleLeft}
        size="small"
        sx={[
          panelToggleSx(theme, isTogglingLeft, "left"),
          {
            left: leftBarVisible ? `calc(${leftBarWidth}% - 9px)` : 8,
            top: "50%",
          },
        ]}
      >
        {leftBarVisible ? (
          <ChevronLeft fontSize="small" />
        ) : (
          <ChevronRight fontSize="small" />
        )}
      </IconButton>
      <Box
        width={leftBarVisible ? `${leftBarWidth}%` : "0%"}
        position="relative"
        className="datasets-list"
        sx={{
          transition: isTogglingLeft
            ? "width 0.3s cubic-bezier(0.4, 0, 0.2, 1), margin 0.3s cubic-bezier(0.4, 0, 0.2, 1), opacity 0.3s ease"
            : "none",
          opacity: leftBarVisible ? 1 : 0,
          overflow: "hidden",
          flexShrink: 0,
        }}
        data-tour={dataTour}
      >
        {leftBarVisible && (
          <>
            {sheets ? (
              <SheetFrame side="left">{children}</SheetFrame>
            ) : (
              children
            )}
            <Box {...bindLeftResize} sx={resizeHandleSx("right")} />
          </>
        )}
      </Box>
    </>
  );
}
