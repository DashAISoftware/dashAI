import type { ComponentType, ReactNode } from "react";
import { Box, Dialog, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import AnalyticsOutlinedIcon from "@mui/icons-material/AnalyticsOutlined";
import { useTranslation } from "react-i18next";
import type { TFunction } from "i18next";
import DialogHeaderView from "../../shared/DialogHeader";
import {
  InfoGrid,
  InfoHeading,
  ParamGrid,
  formatParamValue,
} from "../../models/session/InfoSheet";
import { dialogSurfaceSx, iconTileSx } from "../../../styles/surfaces";
import { formatDate as formatDateJs } from "../../../utils";
import { fieldTitle as fieldTitleJs } from "../../../utils/schema";
import { hasScopeStep as hasScopeStepJs } from "../../../utils/columnEligibility";
import { getColumnTypeLabel as getColumnTypeLabelJs } from "../../../utils/typesLists";
import { kindLabel as kindLabelJs } from "../../documents/documentKinds";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  title: ReactNode;
  subtitle?: ReactNode;
  icon?: ReactNode;
  onClose?: () => void;
}>;
const formatDate = formatDateJs as unknown as (value: unknown) => string;
const fieldTitle = fieldTitleJs as unknown as (
  title: string | undefined,
  key: string,
) => string;
const getColumnTypeLabel = getColumnTypeLabelJs as unknown as (
  type: string,
  t: TFunction,
) => string;
const kindLabel = kindLabelJs as unknown as (
  t: TFunction,
  kind: string,
) => string;

const hasScopeStep = hasScopeStepJs as unknown as (
  metadata: { input_cardinality?: { exact?: number } } | undefined,
) => boolean;

interface ExplorerColumn {
  columnName?: string;
  name?: string;
  dataType?: string;
  valueType?: string;
  type?: string;
  kinds?: string[];
  positions?: number[];
}

interface ColumnRow {
  name: string;
  type: string | null;
  kinds: string[] | null;
  positions: number[] | null;
}

interface ExplorerInfoModalProps {
  open: boolean;
  onClose: () => void;
  explorer: {
    created?: string;
    exploration_type?: string;
    columns?: unknown;
    parameters?: unknown;
  };
  explorerComponent: {
    display_name?: string;
    schema?: { properties?: Record<string, { title?: string }> };
    metadata?: { input_cardinality?: { exact?: number } };
  };
}

function toColumnRows(data: unknown): ColumnRow[] {
  if (Array.isArray(data)) {
    return data.map((item) => {
      const col = (item ?? {}) as ExplorerColumn;
      return {
        name: col.columnName ?? col.name ?? String(item),
        type: col.dataType ?? col.valueType ?? col.type ?? null,
        kinds: Array.isArray(col.kinds) ? col.kinds : null,
        positions: Array.isArray(col.positions) ? col.positions : null,
      };
    });
  }
  if (data && typeof data === "object") {
    return Object.entries(data as Record<string, unknown>).map(
      ([name, info]) => ({
        name,
        type:
          info && typeof info === "object"
            ? ((info as { type?: string }).type ?? null)
            : info == null
              ? null
              : String(info),
        kinds: null,
        positions: null,
      }),
    );
  }
  return [];
}

function EmptyNote({ children }: { children: ReactNode }) {
  return (
    <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
      {children}
    </Typography>
  );
}

function ColumnList({ rows }: { rows: ColumnRow[] }) {
  const theme = useTheme();
  const { t } = useTranslation(["common", "datasets"]);
  return (
    <Box
      component="ul"
      sx={{
        m: 0,
        p: 0,
        listStyle: "none",
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        overflow: "hidden",
      }}
    >
      {rows.map(({ name, type, kinds, positions }, index) => (
        <Box
          component="li"
          key={`${name}-${index}`}
          sx={{
            display: "flex",
            alignItems: "baseline",
            gap: 3,
            px: 4,
            py: 2.5,
            borderTop:
              index === 0 ? "none" : `1px solid ${theme.palette.divider}`,
          }}
        >
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography
              variant="subtitle2"
              sx={{
                fontFamily: "fontFamilyMono",
                fontWeight: 600,
                overflowWrap: "anywhere",
              }}
            >
              {name}
            </Typography>
            {kinds && kinds.length > 0 && (
              <Typography
                variant="body2"
                sx={{ mt: 0.5, color: "text.secondary" }}
              >
                {kinds.map((kind) => kindLabel(t, kind)).join(", ")}
              </Typography>
            )}
            {positions && positions.length > 0 && (
              <Typography
                variant="body2"
                sx={{ mt: 0.5, color: "text.secondary" }}
              >
                {t("datasets:documentNotebook.pickedItems", {
                  positions: positions
                    .map((position) => position + 1)
                    .join(", "),
                })}
              </Typography>
            )}
          </Box>
          {type && (
            <Typography
              variant="body2"
              sx={{ flexShrink: 0, color: "text.secondary" }}
            >
              {getColumnTypeLabel(type, t)}
            </Typography>
          )}
        </Box>
      ))}
    </Box>
  );
}

export default function ExplorerInfoModal({
  open,
  onClose,
  explorer,
  explorerComponent,
}: ExplorerInfoModalProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const name =
    explorerComponent?.display_name || explorer.exploration_type || "";
  const columns = toColumnRows(explorer.columns);
  const parameters =
    explorer.parameters && typeof explorer.parameters === "object"
      ? (explorer.parameters as Record<string, unknown>)
      : {};
  const properties = explorerComponent?.schema?.properties ?? {};
  const hasParameters = Object.keys(parameters).length > 0;
  // An explorer that takes no scope, such as the scatter plot, names its
  // columns in its parameters: an empty Columns section would only mislead.
  const showColumns =
    columns.length > 0 || hasScopeStep(explorerComponent?.metadata);

  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth="md"
      fullWidth
      slotProps={{ paper: { sx: dialogSurfaceSx } }}
    >
      <DialogHeader
        title={t("datasets:label.detailsForExplorer", { name })}
        subtitle={t("datasets:notebook.exploration")}
        icon={
          <Box sx={iconTileSx(theme, theme.palette.primary.main, 32)}>
            <AnalyticsOutlinedIcon sx={{ fontSize: 18 }} />
          </Box>
        }
        onClose={onClose}
      />
      <Box
        sx={{
          px: 6,
          pt: 2,
          pb: 6,
          overflowY: "auto",
          display: "flex",
          flexDirection: "column",
          gap: 5,
        }}
      >
        {explorer.created && (
          <InfoGrid
            minCellWidth={200}
            cells={[
              {
                key: "created",
                label: t("common:created"),
                value: formatDate(explorer.created),
                mono: true,
              },
            ]}
          />
        )}
        {showColumns && (
          <Box>
            <InfoHeading>{t("common:columns")}</InfoHeading>
            {columns.length > 0 ? (
              <ColumnList rows={columns} />
            ) : (
              <EmptyNote>{t("common:noItemsAvailable")}</EmptyNote>
            )}
          </Box>
        )}
        <Box>
          <InfoHeading>{t("common:parameters")}</InfoHeading>
          {hasParameters ? (
            <ParamGrid
              params={parameters}
              label={(key) => fieldTitle(properties[key]?.title, key)}
              shown={(_, value) =>
                value === null || value === undefined
                  ? t("common:none")
                  : formatParamValue(value)
              }
            />
          ) : (
            <EmptyNote>{t("common:noItemsAvailable")}</EmptyNote>
          )}
        </Box>
      </Box>
    </Dialog>
  );
}
