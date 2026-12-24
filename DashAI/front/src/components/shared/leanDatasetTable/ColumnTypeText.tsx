import { Box, Typography } from "@mui/material";
import { useTheme, type Theme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { getColorByColumnType as getColorByColumnTypeJs } from "../../../utils";
import { getColumnTypeLabel } from "../../../utils/typesLists";

const getColorByColumnType = getColorByColumnTypeJs as unknown as (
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
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 1.5,
        color: "text.secondary",
      }}
    >
      <Box
        component="span"
        sx={{
          flexShrink: 0,
          width: 7,
          height: 7,
          borderRadius: "50%",
          bgcolor: getColorByColumnType(type, theme),
        }}
      />
      {getColumnTypeLabel(type, t)}
    </Typography>
  );
}
