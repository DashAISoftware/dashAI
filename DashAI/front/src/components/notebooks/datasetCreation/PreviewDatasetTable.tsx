import {
  memo,
  useCallback,
  useMemo,
  useState,
  type ComponentType,
  type KeyboardEvent,
} from "react";
import { Box, InputBase, Pagination, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import { TypeChangeValidator as TypeChangeValidatorView } from "./TypeChangeValidator";
import InferenceReasonPopover, {
  type InferenceReason,
} from "../dataset/InferenceReasonPopover";
import EncoderChipBase from "../../shared/leanDatasetTable/EncoderChipBase";
import { getColumnTypeLabel } from "../../../utils/typesLists";
import { getColorByColumnType } from "../../../utils";
import cellText, {
  categoryLabel,
  type CategoryLabel,
} from "../../../utils/cellText";

export interface ColumnTypeInfo {
  type?: string;
  dtype?: string | null;
  encoder?: string;
  inference_reason?: InferenceReason | null;
}

export interface TypeChange {
  current_type?: string;
  new_type: string;
  new_dtype: string | null;
}

interface PreviewDatasetTableProps {
  rows: Record<string, unknown>[];
  columnTypes: Record<string, ColumnTypeInfo>;
  file: File | null;
  params: Record<string, unknown>;
  onTypeChange?: (changes: Record<string, TypeChange>) => void;
  onColumnRename?: (oldName: string, newName: string) => void;
  onEncoderChange?: (column: string, encoder: string) => void;
}

const TypeChangeValidator =
  TypeChangeValidatorView as unknown as ComponentType<{
    open: boolean;
    onClose: () => void;
    onConfirm: (changes: Record<string, TypeChange>) => void;
    file: File | null;
    typeChanges: Record<string, TypeChange>;
    params: Record<string, unknown>;
  }>;

const typeColor = getColorByColumnType as unknown as (
  type: string | undefined,
  theme: unknown,
) => string;

const TYPE_TO_DEFAULT_DTYPE: Record<string, string> = {
  Integer: "int64",
  Float: "float64",
  Text: "string",
  Categorical: "string",
  Decimal: "decimal128(8, 0)",
  Binary: "binary",
  Image: "string",
};

const TYPE_OPTIONS = [
  "Integer",
  "Float",
  "Text",
  "Categorical",
  "Date",
  "Image",
];

const PAGE_SIZE = 5;
const COLUMN_NAME = /^[a-zA-Z0-9_]+$/;

const ColumnTypeSelect = memo(function ColumnTypeSelect({
  field,
  value,
  disabled,
  onChange,
}: {
  field: string;
  value?: string;
  disabled: boolean;
  onChange: (field: string, type: string) => void;
}) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const current = value || "Text";
  const tone = typeColor(current, theme);
  return (
    <Box
      sx={{
        position: "relative",
        display: "inline-flex",
        alignItems: "center",
        "&::before": {
          content: '""',
          position: "absolute",
          left: 9,
          width: 7,
          height: 7,
          borderRadius: "50%",
          bgcolor: tone,
          pointerEvents: "none",
        },
      }}
    >
      <Box
        component="select"
        value={current}
        disabled={disabled}
        aria-label={`${t("datasets:label.columnTypeOf", { column: field })}`}
        onChange={(event: React.ChangeEvent<HTMLSelectElement>) =>
          onChange(field, event.target.value)
        }
        sx={{
          height: 26,
          minWidth: 128,
          pl: 6,
          pr: 2,
          fontSize: "body2.fontSize",
          fontWeight: 500,
          fontFamily: "inherit",
          color: "text.primary",
          bgcolor: "background.paper",
          border: `1px solid ${theme.palette.ui.borderMed}`,
          borderRadius: `${theme.layout.radius.control}px`,
          cursor: disabled ? "default" : "pointer",
          outline: "none",
          transition: `border-color ${theme.layout.motion.fast}`,
          "&:hover": { borderColor: theme.palette.primary.main },
          "&:focus-visible": {
            borderColor: theme.palette.primary.main,
          },
        }}
      >
        {TYPE_OPTIONS.map((type) => (
          <option key={type} value={type}>
            {getColumnTypeLabel(type, t)}
          </option>
        ))}
      </Box>
    </Box>
  );
});

function PreviewDatasetTable({
  rows,
  columnTypes,
  file,
  params,
  onTypeChange,
  onColumnRename,
  onEncoderChange,
}: PreviewDatasetTableProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common", "datasets"]);
  const { enqueueSnackbar } = useSnackbar();
  const [showValidator, setShowValidator] = useState(false);
  const [pendingChanges, setPendingChanges] = useState<
    Record<string, TypeChange>
  >({});
  const [editingColumn, setEditingColumn] = useState<string | null>(null);
  const [editValue, setEditValue] = useState("");
  const [columnNames, setColumnNames] = useState<Record<string, string>>({});
  const [page, setPage] = useState(0);

  const encoderLabel = useCallback(
    (encoder?: string | null) => {
      if (encoder === "one_hot") return t("common:encoderOneHot");
      if (encoder === "label") return t("common:encoderLabel");
      return encoder ?? t("common:none");
    },
    [t],
  );

  const requestTypeChange = useCallback(
    (field: string, newType: string) => {
      const currentType = columnTypes[field]?.type;
      if (currentType === newType) return;
      const currentDtype = columnTypes[field]?.dtype;
      const newDtype =
        newType === "Date"
          ? null
          : newType === "Categorical" && currentDtype
            ? currentDtype
            : TYPE_TO_DEFAULT_DTYPE[newType] || "string";
      setPendingChanges({
        [field]: {
          current_type: currentType,
          new_type: newType,
          new_dtype: newDtype,
        },
      });
      setShowValidator(true);
    },
    [columnTypes],
  );

  const closeValidator = useCallback(() => {
    setShowValidator(false);
    setPendingChanges({});
  }, []);

  const confirmChanges = useCallback(
    (changes: Record<string, TypeChange>) => {
      onTypeChange?.(changes);
      closeValidator();
    },
    [onTypeChange, closeValidator],
  );

  const startEdit = (column: string) => {
    setEditingColumn(column);
    setEditValue(columnNames[column] || column);
  };

  const cancelEdit = () => {
    setEditingColumn(null);
    setEditValue("");
  };

  const warn = (key: string) => {
    enqueueSnackbar(t(key), { variant: "warning" });
    cancelEdit();
  };

  const confirmEdit = (oldName: string) => {
    const newName = editValue.trim();
    if (!newName) return warn("common:columnNameCannotBeEmpty");
    if (!COLUMN_NAME.test(newName))
      return warn("common:columnNameInvalidCharacters");
    if (newName === (columnNames[oldName] || oldName)) return cancelEdit();
    const names = Object.keys(columnTypes).map(
      (column) => columnNames[column] || column,
    );
    if (names.includes(newName)) return warn("common:columnNameAlreadyExists");
    setColumnNames((prev) => ({ ...prev, [oldName]: newName }));
    onColumnRename?.(oldName, newName);
    cancelEdit();
  };

  const fields = useMemo(
    () => (rows?.length ? Object.keys(rows[0]) : []),
    [rows],
  );

  const labels = useMemo(() => {
    const byField: Record<string, CategoryLabel | undefined> =
      Object.create(null);
    fields.forEach((field) => {
      const info = columnTypes[field];
      if (info?.type !== "Categorical") return;
      byField[field] = categoryLabel([
        ...rows.map((row) => row[field]),
        ...(info.inference_reason?.sample_values ?? []),
      ]);
    });
    return byField;
  }, [fields, rows, columnTypes]);

  const pageRows = useMemo(
    () => rows?.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE) ?? [],
    [rows, page],
  );

  const typeCounts = useMemo(() => {
    const counts = new Map<string, number>();
    fields.forEach((field) => {
      const type = columnTypes[field]?.type || "Text";
      counts.set(type, (counts.get(type) ?? 0) + 1);
    });
    return [...counts.entries()];
  }, [fields, columnTypes]);

  const cellBorder = `1px solid ${theme.palette.divider}`;

  return (
    <>
      <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1.5, mb: 3 }}>
        {typeCounts.map(([type, count]) => {
          const tone = typeColor(type, theme);
          return (
            <Box
              key={type}
              component="span"
              sx={{
                display: "inline-flex",
                alignItems: "center",
                gap: 1.5,
                height: 24,
                px: 2.5,
                borderRadius: `${theme.layout.radius.pill}px`,
                fontSize: "body2.fontSize",
                fontWeight: 600,
                color: "text.primary",
                bgcolor: alpha(tone, 0.1),
                border: `1px solid ${alpha(tone, 0.35)}`,
              }}
            >
              <Box
                component="span"
                sx={{
                  width: 7,
                  height: 7,
                  borderRadius: "50%",
                  bgcolor: tone,
                }}
              />
              <Box
                component="span"
                sx={{
                  fontFamily: "fontFamilyMono",
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                {count}
              </Box>
              {getColumnTypeLabel(type, t)}
            </Box>
          );
        })}
      </Box>

      <Box
        sx={{
          overflowX: "auto",
          border: `1px solid ${theme.palette.ui.borderMed}`,
          borderRadius: `${theme.layout.radius.surface}px`,
        }}
      >
        <Box
          component="table"
          sx={{
            borderCollapse: "separate",
            borderSpacing: 0,
            width: "max-content",
            minWidth: "100%",
          }}
        >
          <thead>
            <tr>
              {fields.map((field) => {
                const columnType = columnTypes[field];
                const displayName = columnNames[field] || field;
                return (
                  <Box
                    component="th"
                    key={field}
                    scope="col"
                    sx={{
                      px: 3,
                      py: 2.5,
                      minWidth: 160,
                      textAlign: "center",
                      verticalAlign: "top",
                      whiteSpace: "nowrap",
                      bgcolor: "background.box",
                      borderBottom: cellBorder,
                    }}
                  >
                    <Box
                      sx={{
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "center",
                        gap: 1.5,
                      }}
                    >
                      {editingColumn === field ? (
                        <InputBase
                          autoFocus
                          value={editValue}
                          onChange={(event) => setEditValue(event.target.value)}
                          onKeyDown={(event: KeyboardEvent) => {
                            if (event.key === "Enter") confirmEdit(field);
                            else if (event.key === "Escape") cancelEdit();
                          }}
                          onBlur={() => confirmEdit(field)}
                          inputProps={{
                            "aria-label": t("common:renameColumn"),
                          }}
                          sx={{
                            width: "100%",
                            height: 26,
                            px: 1.5,
                            fontSize: "subtitle2.fontSize",
                            fontWeight: 600,
                            border: `1px solid ${theme.palette.primary.main}`,
                            borderRadius: `${theme.layout.radius.control}px`,
                            bgcolor: "background.paper",
                          }}
                        />
                      ) : (
                        <Tooltip title={t("common:renameColumn")} arrow>
                          <Typography
                            variant="subtitle2"
                            component="span"
                            role="button"
                            tabIndex={0}
                            onDoubleClick={() => startEdit(field)}
                            onKeyDown={(event: KeyboardEvent) => {
                              if (event.key === "Enter") startEdit(field);
                            }}
                            sx={{
                              fontWeight: 600,
                              cursor: "text",
                              borderRadius: "4px",
                              "&:hover": { color: "primary.main" },
                              "&:focus-visible": {
                                outline: `2px solid ${theme.palette.primary.main}`,
                                outlineOffset: 2,
                              },
                            }}
                          >
                            {displayName}
                          </Typography>
                        </Tooltip>
                      )}
                      <Box
                        sx={{ display: "flex", alignItems: "center", gap: 0.5 }}
                      >
                        <ColumnTypeSelect
                          field={displayName}
                          value={columnType?.type}
                          disabled={editingColumn === field}
                          onChange={(_, type) => requestTypeChange(field, type)}
                        />
                        <InferenceReasonPopover
                          columnName={displayName}
                          reason={columnType?.inference_reason}
                          label={labels[field]}
                        />
                      </Box>
                      {columnType?.type === "Categorical" &&
                        columnType?.encoder && (
                          <EncoderChipBase
                            encoder={columnType.encoder}
                            encoderLabel={encoderLabel}
                            onSelect={(encoder) =>
                              onEncoderChange?.(field, encoder)
                            }
                          />
                        )}
                    </Box>
                  </Box>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {pageRows.map((row, rowIndex) => (
              <Box
                component="tr"
                key={page * PAGE_SIZE + rowIndex}
                sx={{
                  "&:hover td": { bgcolor: theme.palette.action.hover },
                  "&:last-of-type td": { borderBottom: "none" },
                }}
              >
                {fields.map((field) => {
                  const value = row[field];
                  const text = (labels[field] ?? cellText)(value);
                  const isImage =
                    typeof value === "string" && value.startsWith("data:image");
                  return (
                    <Box
                      component="td"
                      key={field}
                      title={isImage || value == null ? undefined : text}
                      sx={{
                        px: 3,
                        py: 2,
                        maxWidth: 320,
                        fontSize: "subtitle2.fontSize",
                        color: "text.primary",
                        whiteSpace: "nowrap",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        verticalAlign: "middle",
                        borderBottom: cellBorder,
                      }}
                    >
                      {isImage ? (
                        <Box
                          component="img"
                          src={value as string}
                          alt={t("common:columnImage", {
                            column: columnNames[field] || field,
                          })}
                          sx={{
                            maxHeight: 48,
                            maxWidth: 48,
                            objectFit: "contain",
                            borderRadius: "4px",
                          }}
                        />
                      ) : (
                        text
                      )}
                    </Box>
                  );
                })}
              </Box>
            ))}
          </tbody>
        </Box>
      </Box>

      {rows?.length > PAGE_SIZE && (
        <Box sx={{ display: "flex", justifyContent: "flex-end", pt: 2 }}>
          <Pagination
            size="small"
            count={Math.ceil(rows.length / PAGE_SIZE)}
            page={page + 1}
            onChange={(_event, value) => setPage(value - 1)}
            siblingCount={0}
            showFirstButton
            showLastButton
          />
        </Box>
      )}

      <TypeChangeValidator
        open={showValidator}
        onClose={closeValidator}
        onConfirm={confirmChanges}
        file={file}
        typeChanges={pendingChanges}
        params={params}
      />
    </>
  );
}

export default memo(PreviewDatasetTable);
