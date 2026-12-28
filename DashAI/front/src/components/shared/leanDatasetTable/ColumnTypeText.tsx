import { memo } from "react";
import { useTheme, type Theme } from "@mui/material/styles";
import type { TFunction } from "i18next";
import { getTextColorByColumnType as getTextColorByColumnTypeJs } from "../../../utils";
import { getColumnTypeLabel } from "../../../utils/typesLists";

const getTextColorByColumnType = getTextColorByColumnTypeJs as unknown as (
  type: string,
  theme: Theme,
) => string;

interface ColumnTypeTextProps {
  type?: string;
  t: TFunction;
}

const ColumnTypeText = memo(function ColumnTypeText({
  type,
  t,
}: ColumnTypeTextProps) {
  const theme = useTheme();
  if (!type) return null;
  return (
    <span
      className="lean-type-text"
      style={{ color: getTextColorByColumnType(type, theme) }}
    >
      {getColumnTypeLabel(type, t)}
    </span>
  );
});

export default ColumnTypeText;
