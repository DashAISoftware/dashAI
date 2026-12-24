import { Typography } from "@mui/material";
import { useTheme, type Theme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { getTextColorByColumnType as getTextColorByColumnTypeJs } from "../../../utils";
import { getColumnTypeLabel } from "../../../utils/typesLists";

const getTextColorByColumnType = getTextColorByColumnTypeJs as unknown as (
  type: string,
  theme: Theme,
) => string;

interface ColumnTypeTextProps {
  type?: string;
}

export default function ColumnTypeText({ type }: ColumnTypeTextProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  if (!type) return null;
  return (
    <Typography
      component="span"
      variant="code"
      sx={{ color: getTextColorByColumnType(type, theme) }}
    >
      {getColumnTypeLabel(type, t)}
    </Typography>
  );
}
