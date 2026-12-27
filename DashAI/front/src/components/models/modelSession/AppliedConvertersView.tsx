import {
  useEffect,
  useMemo,
  useState,
  type ComponentType,
  type DragEvent,
  type ReactNode,
} from "react";
import { Box, IconButton, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme, type Theme } from "@mui/material/styles";
import TransformIcon from "@mui/icons-material/Transform";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { getColumnTypeLabel as getColumnTypeLabelJs } from "../../../utils/typesLists";
import { getColorByColumnType as getColorByColumnTypeJs } from "../../../utils";
import { getComponents } from "../../../api/component";
import DeleteConfirmationModalView from "../../threeSectionLayout/DeleteConfirmationModal";
import ItemsToDeleteListView from "../../notebooks/converter/ItemsToDeleteList";
import { useExplorersAndConverters } from "../../notebooks/context/ExplorersAndConvertersContext";
import Callout from "../../shared/Callout";
import { iconTileSx } from "../../../styles/surfaces";
import {
  buildStepDisplayNames as buildStepDisplayNamesJs,
  labelForRef as labelForRefJs,
  stateToOptions as stateToOptionsJs,
} from "./sessionColumnRefs";
import { formatStructureMessage as formatStructureMessageJs } from "./structureMessages";
import EmptyStateMark from "../../shared/logo/EmptyStateMark";
import { logoPatternSx } from "../../shared/logo/logoPatternSx";

export interface SessionStep {
  converter: string;
  params?: Record<string, unknown>;
  scope: unknown[];
}

interface StructureMessage {
  code: string;
  params?: Record<string, unknown>;
}

interface StepStructure {
  status?: "ok" | "error" | "blocked";
  error?: StructureMessage;
  warnings?: StructureMessage[];
  added?: unknown[];
}

export interface PreprocessingStructure {
  valid?: boolean;
  final?: unknown[];
  steps?: StepStructure[];
}

interface ConverterMeta {
  name: string;
  display_name?: string;
  description?: string;
  metadata?: { short_description?: string };
}

interface SessionDraft {
  preprocessing?: SessionStep[];
  [key: string]: unknown;
}

const getColumnTypeLabel = getColumnTypeLabelJs as unknown as (
  type: string,
  t: TFunction,
) => string;

const getColorByColumnType = getColorByColumnTypeJs as unknown as (
  type: string,
  theme: Theme,
) => string;

const buildStepDisplayNames = buildStepDisplayNamesJs as unknown as (
  steps: SessionStep[],
  meta: Record<string, ConverterMeta>,
) => string[];

const labelForRef = labelForRefJs as unknown as (
  ref: unknown,
  names: string[],
  t: TFunction,
) => string;

const stateToOptions = stateToOptionsJs as unknown as (
  state: unknown[] | undefined,
  names: string[],
  t: TFunction,
) => {
  allKeys: string[];
  columnTypes: Record<string, { type?: string | null }>;
  optionLabels: Record<string, string>;
};

const formatStructureMessage = formatStructureMessageJs as unknown as (
  t: TFunction,
  message: StructureMessage | undefined,
) => string;

const DeleteConfirmationModal =
  DeleteConfirmationModalView as unknown as ComponentType<{
    open: boolean;
    onClose: () => void;
    onConfirm: () => void;
    content: ReactNode;
  }>;

const ItemsToDeleteList = ItemsToDeleteListView as unknown as ComponentType<{
  items: { id: number; type: string; converter: string }[];
}>;

const TOOL_TYPE = "application/x-dashai-tool";

function ColumnChip({ label, type }: { label: string; type?: string | null }) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  return (
    <Box
      component="li"
      sx={{
        display: "inline-flex",
        alignItems: "baseline",
        gap: 1.25,
        maxWidth: "100%",
        height: 24,
        px: 2,
        lineHeight: "22px",
        borderRadius: "6px",
        border: `1px solid ${theme.palette.ui.borderMed}`,
        bgcolor: "background.box",
        fontSize: "subtitle2.fontSize",
      }}
    >
      <Box
        component="span"
        sx={{
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
        }}
      >
        {label}
      </Box>
      {type && (
        <Box
          component="span"
          sx={{
            display: "inline-flex",
            alignItems: "center",
            alignSelf: "center",
            gap: 1,
            fontFamily: "fontFamilyMono",
            fontSize: "code.fontSize",
            color: "text.secondary",
          }}
        >
          <Box
            component="span"
            aria-hidden
            sx={{
              width: 6,
              height: 6,
              borderRadius: "50%",
              flexShrink: 0,
              bgcolor: getColorByColumnType(type, theme),
            }}
          />
          {getColumnTypeLabel(type, t)}
        </Box>
      )}
    </Box>
  );
}

function StateChips({
  items,
  stepDisplayNames,
}: {
  items: unknown[];
  stepDisplayNames: string[];
}) {
  const { t } = useTranslation(["models"]);
  const { allKeys, columnTypes, optionLabels } = stateToOptions(
    items,
    stepDisplayNames,
    t,
  );
  if (allKeys.length === 0) {
    return (
      <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
        {t("models:sessionConfig.noOutput")}
      </Typography>
    );
  }
  return (
    <Box
      component="ul"
      sx={{
        listStyle: "none",
        m: 0,
        p: 0,
        display: "flex",
        flexWrap: "wrap",
        gap: 1,
      }}
    >
      {allKeys.map((key) => (
        <ColumnChip
          key={key}
          label={optionLabels[key] || key}
          type={columnTypes[key]?.type}
        />
      ))}
    </Box>
  );
}

function Cell({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Box sx={{ minWidth: 0 }}>
      <Typography variant="body2" sx={{ color: "text.secondary", mb: 0.75 }}>
        {label}
      </Typography>
      {children}
    </Box>
  );
}

function SessionConverterCard({
  step,
  index,
  displayName,
  description,
  onDelete,
  stepStructure,
  stepDisplayNames,
}: {
  step: SessionStep;
  index: number;
  displayName: string;
  description?: string;
  onDelete: (index: number) => void;
  stepStructure?: StepStructure;
  stepDisplayNames: string[];
}) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "models", "common"]);
  const status = stepStructure?.status;
  const tone = theme.palette.accent?.teal ?? theme.palette.primary.main;
  const scope = step.scope
    .map((ref) => labelForRef(ref, stepDisplayNames, t))
    .join(", ");

  return (
    <Box
      component="article"
      aria-label={displayName}
      data-testid={`session-converter-card-${index}`}
      data-status={status || "pending"}
      sx={{
        bgcolor: "background.paper",
        border: `1px solid ${
          status === "error"
            ? alpha(theme.palette.error.main, 0.7)
            : theme.palette.ui.borderMed
        }`,
        borderRadius: `${theme.layout.radius.surface}px`,
        overflow: "hidden",
        opacity: status === "blocked" ? 0.6 : 1,
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 2.5,
          px: 3.5,
          py: 2.5,
          borderBottom: `1px solid ${theme.palette.divider}`,
        }}
      >
        <Typography
          variant="code"
          component="span"
          aria-label={t("datasets:notebook.stepNumber", { index: index + 1 })}
          sx={{
            minWidth: 22,
            fontWeight: 600,
            color: "text.secondary",
          }}
        >
          {String(index + 1).padStart(2, "0")}
        </Typography>
        <Box sx={iconTileSx(theme, tone, 30)}>
          <TransformIcon sx={{ fontSize: 17 }} />
        </Box>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography variant="h5" component="p" noWrap>
            {displayName}
          </Typography>
          <Typography variant="caption" component="p" color="text.secondary">
            {t("datasets:notebook.transformation")}
          </Typography>
        </Box>
        <Tooltip title={t("common:delete")}>
          <IconButton
            size="small"
            aria-label={t("common:remove")}
            onClick={() => onDelete(index)}
            sx={{
              borderRadius: `${theme.layout.radius.control}px`,
              color: "text.secondary",
              "&:hover": { color: "error.main" },
            }}
          >
            <DeleteOutlineIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      </Box>
      <Box sx={{ px: 3.5, py: 3, display: "grid", gap: 3 }}>
        {status === "error" && (
          <Box
            role="alert"
            sx={{
              display: "flex",
              alignItems: "flex-start",
              gap: 1.5,
              color: "error.main",
              fontSize: "subtitle2.fontSize",
            }}
          >
            <ErrorOutlineIcon sx={{ fontSize: 18, mt: 0.125 }} />
            <span>{formatStructureMessage(t, stepStructure?.error)}</span>
          </Box>
        )}
        {status === "blocked" && (
          <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
            {t("models:structure.blocked")}
          </Typography>
        )}
        {description && (
          <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
            {description}
          </Typography>
        )}
        <Box
          sx={{
            display: "grid",
            gap: 3,
            gridTemplateColumns: {
              xs: "minmax(0, 1fr)",
              md: "minmax(0, 1fr) minmax(0, 1fr)",
            },
          }}
        >
          <Cell label={t("datasets:label.scopeColumns")}>
            <Typography
              variant="subtitle2"
              sx={{ fontWeight: 600, overflowWrap: "anywhere" }}
            >
              {scope}
            </Typography>
          </Cell>
          <Cell label={t("datasets:label.converterOutput")}>
            <StateChips
              items={stepStructure?.added || []}
              stepDisplayNames={stepDisplayNames}
            />
          </Cell>
        </Box>
        {(stepStructure?.warnings || []).map((warning, i) => (
          <Typography
            variant="body2"
            key={`${warning.code}-${i}`}
            sx={{ color: "warning.main" }}
          >
            {formatStructureMessage(t, warning)}
          </Typography>
        ))}
      </Box>
    </Box>
  );
}

function DatasetStatePanel({
  finalState,
  stepDisplayNames,
}: {
  finalState: unknown[];
  stepDisplayNames: string[];
}) {
  const theme = useTheme();
  const { t } = useTranslation(["models"]);
  const [open, setOpen] = useState(true);
  return (
    <Box
      component="section"
      sx={{
        bgcolor: "background.paper",
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.sheet - 2}px`,
        overflow: "hidden",
      }}
    >
      <Box
        component="button"
        type="button"
        onClick={() => setOpen((previous) => !previous)}
        aria-expanded={open}
        sx={{
          width: "100%",
          display: "flex",
          alignItems: "center",
          gap: 2,
          px: 3.5,
          py: 2.5,
          border: "none",
          background: "none",
          color: "inherit",
          font: "inherit",
          textAlign: "left",
          cursor: "pointer",
          "&:focus-visible": {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: -2,
          },
        }}
      >
        <Typography variant="subtitle1" sx={{ flex: 1, fontWeight: 700 }}>
          {t("models:structure.currentState")}
        </Typography>
        <Typography
          component="p"
          variant="code"
          sx={{
            color: "text.secondary",
          }}
        >
          {finalState.length}
        </Typography>
        <ExpandMoreIcon
          sx={{
            fontSize: 20,
            color: "text.secondary",
            transform: open ? "rotate(180deg)" : "none",
            transition: `transform ${theme.layout.motion.base} ${theme.layout.motion.easing}`,
          }}
        />
      </Box>
      {open && (
        <Box sx={{ px: 3.5, pb: 3 }}>
          <StateChips items={finalState} stepDisplayNames={stepDisplayNames} />
        </Box>
      )}
    </Box>
  );
}

interface AppliedConvertersViewProps {
  newExp: SessionDraft;
  setNewExp: (next: SessionDraft) => void;
  structure: PreprocessingStructure | null;
  structureError?: unknown;
}

export default function AppliedConvertersView({
  newExp,
  setNewExp,
  structure,
  structureError = null,
}: AppliedConvertersViewProps) {
  const { t, i18n } = useTranslation([
    "experiments",
    "models",
    "datasets",
    "common",
  ]);
  const theme = useTheme();
  const { setPendingDropTool } = useExplorersAndConverters() as unknown as {
    setPendingDropTool: (tool: unknown) => void;
  };
  const [convertersMeta, setConvertersMeta] = useState<
    Record<string, ConverterMeta>
  >({});
  const [deleteIndex, setDeleteIndex] = useState<number | null>(null);
  const [isDragOver, setIsDragOver] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const steps = useMemo(
    () => newExp.preprocessing || [],
    [newExp.preprocessing],
  );

  useEffect(() => {
    const onStart = (event: globalThis.DragEvent) => {
      if (event.dataTransfer?.types.includes(TOOL_TYPE)) setIsDragging(true);
    };
    const onEnd = () => {
      setIsDragging(false);
      setIsDragOver(false);
    };
    window.addEventListener("dragstart", onStart);
    window.addEventListener("dragend", onEnd);
    return () => {
      window.removeEventListener("dragstart", onStart);
      window.removeEventListener("dragend", onEnd);
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    (
      getComponents({
        selectTypes: ["Converter"],
      } as never) as unknown as Promise<ConverterMeta[]>
    )
      .then((data) => {
        if (cancelled) return;
        setConvertersMeta(
          Object.fromEntries((data || []).map((item) => [item.name, item])),
        );
      })
      .catch((error) =>
        console.error("Failed to fetch converter metadata:", error),
      );
    return () => {
      cancelled = true;
    };
  }, [i18n.language]);
  const stepDisplayNames = buildStepDisplayNames(steps, convertersMeta);

  const itemsToDelete = useMemo(() => {
    if (deleteIndex === null) return [];
    return steps.slice(deleteIndex).map((_, i) => ({
      id: deleteIndex + i,
      type: "converter",
      converter: stepDisplayNames[deleteIndex + i],
    }));
  }, [steps, deleteIndex, stepDisplayNames]);

  const handleConfirmDelete = () => {
    if (deleteIndex === null) return;
    setNewExp({ ...newExp, preprocessing: steps.slice(0, deleteIndex) });
    setDeleteIndex(null);
  };

  const accepts = (event: DragEvent) =>
    event.dataTransfer.types.includes(TOOL_TYPE);

  return (
    <Box
      onDragOver={(event) => {
        if (!accepts(event)) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = "copy";
      }}
      onDragEnter={(event) => {
        if (!accepts(event)) return;
        event.preventDefault();
        setIsDragOver(true);
      }}
      onDragLeave={(event) => {
        const related = event.relatedTarget as Node | null;
        if (!related || !event.currentTarget.contains(related)) {
          setIsDragOver(false);
        }
      }}
      onDrop={(event) => {
        event.preventDefault();
        setIsDragOver(false);
        try {
          const tool = JSON.parse(event.dataTransfer.getData(TOOL_TYPE));
          if (tool?.name) setPendingDropTool(tool);
        } catch {
          setIsDragOver(false);
        }
      }}
      sx={{
        position: "relative",
        flex: 1,
        display: "flex",
        flexDirection: "column",
        gap: 3,
        borderRadius: `${theme.layout.radius.sheet - 2}px`,
        outline: isDragOver
          ? `2px dashed ${theme.palette.primary.main}`
          : isDragging
            ? `2px dashed ${theme.palette.ui.borderDark}`
            : "none",
        outlineOffset: 4,
      }}
    >
      {isDragging && (
        <Box
          sx={{
            position: "absolute",
            inset: 0,
            zIndex: 10,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            borderRadius: `${theme.layout.radius.sheet - 2}px`,
            bgcolor: isDragOver
              ? alpha(theme.palette.primary.main, 0.08)
              : alpha(theme.palette.background.paper, 0.7),
            pointerEvents: "none",
          }}
        >
          <Typography
            variant="h5"
            component="p"
            sx={{ color: isDragOver ? "primary.main" : "text.secondary" }}
          >
            {t("datasets:label.dropToolHere")}
          </Typography>
        </Box>
      )}

      {Boolean(structureError) && (
        <Callout
          tone={theme.palette.error.main}
          Icon={ErrorOutlineIcon}
          title={t("models:structure.loadError")}
        />
      )}

      {structure && (
        <DatasetStatePanel
          finalState={structure.final || []}
          stepDisplayNames={stepDisplayNames}
        />
      )}

      {steps.length === 0 ? (
        <Box
          sx={{
            flex: 1,
            minHeight: 160,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            gap: 1,
            px: 4,
            textAlign: "center",
            borderRadius: `${theme.layout.radius.sheet - 2}px`,
            border: `1px dashed ${theme.palette.ui.borderMed}`,
            ...logoPatternSx(theme),
          }}
        >
          <EmptyStateMark sx={{ mb: 1 }} />
          <Typography variant="h5" component="p">
            {t("experiments:label.noConverterAdded")}
          </Typography>
          <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
            {t("models:sessionConfig.addConverterHint")}
          </Typography>
        </Box>
      ) : (
        <Box
          component="ol"
          aria-label={t("models:sessionConfig.stepPreprocessing")}
          sx={{ listStyle: "none", m: 0, p: 0, display: "grid", gap: 3 }}
        >
          {steps.map((step, index) => {
            const meta = convertersMeta[step.converter];
            return (
              <Box component="li" key={`${step.converter}-${index}`}>
                <SessionConverterCard
                  step={step}
                  index={index}
                  displayName={stepDisplayNames[index]}
                  description={
                    meta?.description || meta?.metadata?.short_description
                  }
                  onDelete={(i) => setDeleteIndex(i)}
                  stepStructure={structure?.steps?.[index]}
                  stepDisplayNames={stepDisplayNames}
                />
              </Box>
            );
          })}
        </Box>
      )}

      <DeleteConfirmationModal
        open={deleteIndex !== null}
        onClose={() => setDeleteIndex(null)}
        onConfirm={handleConfirmDelete}
        content={
          <Box>
            <Typography variant="body1">
              {t("models:sessionConfig.deleteConverterConfirmation", {
                converter:
                  deleteIndex !== null ? stepDisplayNames[deleteIndex] : "",
              })}
            </Typography>
            <ItemsToDeleteList items={itemsToDelete} />
          </Box>
        }
      />
    </Box>
  );
}
