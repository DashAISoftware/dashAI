import { Box, IconButton, Tooltip, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import TransformIcon from "@mui/icons-material/Transform";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { formatDate as formatDateJs } from "../../../pages/results/constants/formatDate";
import { iconTileSx } from "../../../styles/surfaces";
import useComponentDisplayNames from "../../../hooks/useComponentDisplayNames";
import { describeItemScope as describeItemScopeJs } from "../documentNotebook/documentItems";

interface HistoryConverter {
  id: number;
  converter: string;
  created: string;
  parameters?: {
    scope?: { columns?: { columnName: string }[]; rows?: (number | string)[] };
  };
}

interface ConverterHistoryListProps {
  converters: HistoryConverter[];
  onConverterDelete?: (converter: HistoryConverter) => void;
  showDeleteButtons?: boolean;
  documentMode?: boolean;
}

const formatDate = formatDateJs as unknown as (value: string) => string;

const describeItemScope = describeItemScopeJs as unknown as (
  t: TFunction,
  column: unknown,
) => string;

export default function ConverterHistoryList({
  converters,
  onConverterDelete,
  showDeleteButtons = false,
  documentMode = false,
}: ConverterHistoryListProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common", "datasets"]);
  const displayName = useComponentDisplayNames(
    converters.map((converter) => converter.converter),
  );
  return (
    <Box
      component="ol"
      sx={{
        listStyle: "none",
        m: 0,
        p: 0,
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        overflow: "hidden",
      }}
    >
      {converters.map((converter, index) => {
        const scope = converter.parameters?.scope;
        const columns = scope?.columns?.length
          ? scope.columns.map((column) => column.columnName).join(", ")
          : t("common:all");
        const rows = scope?.rows?.length
          ? scope.rows.map((row) => Number(row) - 1).join(", ")
          : t("common:all");
        return (
          <Box
            component="li"
            key={converter.id}
            sx={{
              display: "flex",
              alignItems: "flex-start",
              gap: 2.5,
              px: 3,
              py: 2.5,
              borderTop:
                index === 0 ? "none" : `1px solid ${theme.palette.divider}`,
            }}
          >
            <Typography
              sx={{
                minWidth: 20,
                pt: 0.75,
                fontFamily: '"Geist Mono", monospace',
                fontSize: 11.5,
                fontWeight: 600,
                color: "text.secondary",
              }}
            >
              {String(index + 1).padStart(2, "0")}
            </Typography>
            <Box sx={iconTileSx(theme, theme.palette.accent.purple, 28)}>
              <TransformIcon sx={{ fontSize: 16 }} />
            </Box>
            <Box sx={{ flex: 1, minWidth: 0 }}>
              <Typography sx={{ fontSize: 13.5, fontWeight: 600 }}>
                {displayName(converter.converter)}
              </Typography>
              {scope && documentMode && (
                <Typography
                  sx={{
                    mt: 0.5,
                    fontSize: 12,
                    color: "text.secondary",
                    whiteSpace: "pre-line",
                    overflowWrap: "anywhere",
                  }}
                >
                  {(scope.columns ?? [])
                    .map((column) => describeItemScope(t, column))
                    .join("\n")}
                </Typography>
              )}
              {scope && !documentMode && (
                <Typography
                  sx={{
                    mt: 0.5,
                    fontSize: 12,
                    color: "text.secondary",
                    overflowWrap: "anywhere",
                  }}
                >
                  {t("datasets:label.scopeColumns")}: {columns}
                  <br />
                  {t("datasets:label.scopeRows")}: {rows}
                </Typography>
              )}
              <Typography
                sx={{ mt: 0.5, fontSize: 11.5, color: "text.secondary" }}
              >
                {formatDate(converter.created)}
              </Typography>
            </Box>
            {showDeleteButtons && onConverterDelete && (
              <Tooltip title={t("common:delete")}>
                <IconButton
                  size="small"
                  aria-label={t("common:delete")}
                  onClick={() => onConverterDelete(converter)}
                  sx={{
                    borderRadius: `${theme.layout.radius.control}px`,
                    color: "text.secondary",
                    "&:hover": { color: "error.main" },
                  }}
                >
                  <DeleteOutlineIcon fontSize="small" />
                </IconButton>
              </Tooltip>
            )}
          </Box>
        );
      })}
    </Box>
  );
}
