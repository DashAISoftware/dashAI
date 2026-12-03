import { createContext, useContext } from "react";

export const SheetLayoutContext = createContext<boolean>(false);

export function useSheetLayout(): boolean {
  return useContext(SheetLayoutContext);
}
