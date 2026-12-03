import type { ReactNode } from "react";
import { Box } from "@mui/material";
import CenterBox from "../panelContainers/CenterBox";
import { useThreePanelLayoutValue } from "./layoutValue";
import { useSheetLayout } from "../../layout/sheetLayout";
import SheetFrame from "../panelContainers/SheetFrame";

interface CenterPanelProps {
  children?: ReactNode;
  "data-tour"?: string;
}

export default function CenterPanel({
  children,
  "data-tour": dataTour,
}: CenterPanelProps) {
  const sheets = useSheetLayout();
  const { centerWidth, isTogglingLeft, isTogglingRight } =
    useThreePanelLayoutValue();

  return (
    <Box
      width={`${centerWidth}%`}
      sx={{
        minWidth: 0,
        transition:
          isTogglingLeft || isTogglingRight
            ? "width 0.3s cubic-bezier(0.4, 0, 0.2, 1), margin 0.3s cubic-bezier(0.4, 0, 0.2, 1)"
            : "none",
      }}
      data-tour={dataTour}
    >
      {sheets ? (
        <SheetFrame side="center">
          <CenterBox>{children}</CenterBox>
        </SheetFrame>
      ) : (
        <CenterBox>{children}</CenterBox>
      )}
    </Box>
  );
}
