import { useContext } from "react";
import { ThreePanelLayoutContext } from "./ThreePanelLayoutContext";

export interface ResizeBinding {
  onMouseDown: () => void;
}

export interface ThreePanelLayoutValue {
  leftBarVisible: boolean;
  rightBarVisible: boolean;
  leftBarWidth: number;
  rightBarWidth: number;
  centerWidth: number;
  handleToggleLeft: () => void;
  handleToggleRight: () => void;
  isTogglingLeft: boolean;
  isTogglingRight: boolean;
  bindLeftResize: ResizeBinding;
  bindRightResize: ResizeBinding;
}

export function useThreePanelLayoutValue(): ThreePanelLayoutValue {
  const value = useContext(
    ThreePanelLayoutContext,
  ) as unknown as ThreePanelLayoutValue | null;
  if (!value) {
    throw new Error(
      "useThreePanelLayoutValue must be used within a ThreePanelLayoutProvider",
    );
  }
  return value;
}
