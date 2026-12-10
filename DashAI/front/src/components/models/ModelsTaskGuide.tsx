import {
  useEffect,
  useMemo,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import {
  Box,
  ButtonBase,
  IconButton,
  Tooltip,
  Typography,
} from "@mui/material";
import { useTheme, type Theme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import MenuBookOutlinedIcon from "@mui/icons-material/MenuBookOutlined";
import CloseIcon from "@mui/icons-material/Close";
import PlayArrowRoundedIcon from "@mui/icons-material/PlayArrowRounded";
import KeyIcon from "@mui/icons-material/VpnKeyOutlined";
import type { TFunction } from "i18next";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import SectionHeader from "../threeSectionLayout/SectionHeader";
import { TagChip } from "../shared/TagChip";
import LoadingText from "../shared/LoadingText";
import { iconTileSx } from "../../styles/surfaces";
import { dashButtonSx } from "../../styles/dashButton";
import { getColumnTypeLabel as getColumnTypeLabelJs } from "../../utils/typesLists";
import { getColorByColumnType as getColorByColumnTypeJs } from "../../utils";
import { iconByName as iconByNameJs } from "./model/ModelIcon";
import ModelDownloadStatusIconView from "./model/ModelDownloadStatusIcon";
import {
  getComponentCredentialState as getCredentialStateJs,
  useCredentialStatuses as useCredentialStatusesJs,
} from "../credentials/credentialStatus";
import {
  datasetFitsTask,
  isUnsupervised,
  taskDisplayName,
  useDatasetColumnTypes,
  useModelsSlice,
  type ColumnRole,
  type ModelComponent,
  type ModelSession,
  type ModelTask,
  type ModelsDataset,
} from "./modelsTypes";

const iconByName = iconByNameJs as unknown as (
  name?: string,
) => ComponentType<SvgIconProps>;

const getColumnTypeLabel = getColumnTypeLabelJs as unknown as (
  type: string,
  t: TFunction,
) => string;

const getColorByColumnType = getColorByColumnTypeJs as unknown as (
  type: string,
  theme: Theme,
) => string;

const ModelDownloadStatusIcon =
  ModelDownloadStatusIconView as unknown as ComponentType<{
    model: ModelComponent;
    disabled?: boolean;
  }>;

const useCredentialStatuses = useCredentialStatusesJs as unknown as () => {
  statuses: Record<string, boolean>;
  loaded: boolean;
};

const getComponentCredentialState = getCredentialStateJs as unknown as (
  component: ModelComponent,
  statuses: Record<string, boolean>,
  loaded: boolean,
) => { locked: boolean; requiredPlatforms: string };

function GuideModelRow({ model }: { model: ModelComponent }) {
  const { t } = useTranslation(["credentials"]);
  const { statuses, loaded } = useCredentialStatuses();
  const { locked, requiredPlatforms } = getComponentCredentialState(
    model,
    statuses,
    loaded,
  );
  const requiresDownload = Boolean(model.metadata?.requires_download);
  return (
    <Box
      component="li"
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 1.5,
        minHeight: 30,
        px: 3,
        py: 0.25,
        fontSize: 13,
      }}
    >
      <Box
        component="span"
        sx={{
          flex: 1,
          minWidth: 0,
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
        }}
      >
        {model.display_name || model.name}
      </Box>
      {locked && (
        <Tooltip
          title={t("credentials:requiredTooltip", {
            platform: requiredPlatforms,
          })}
        >
          <KeyIcon
            aria-label={t("credentials:requiredTooltip", {
              platform: requiredPlatforms,
            })}
            sx={{ fontSize: 16 }}
            color="warning"
          />
        </Tooltip>
      )}
      {requiresDownload && (
        <ModelDownloadStatusIcon model={model} disabled={locked} />
      )}
    </Box>
  );
}

const DATASET_LIMIT = 5;
const SESSION_LIMIT = 4;
const MODEL_LIMIT = 8;

const byRecent = (a: ModelSession, b: ModelSession) =>
  String(b.last_modified ?? b.created ?? "").localeCompare(
    String(a.last_modified ?? a.created ?? ""),
  );

function GuideRow({
  primary,
  secondary,
  onClick,
}: {
  primary: string;
  secondary?: string;
  onClick?: () => void;
}) {
  const theme = useTheme();
  return (
    <ButtonBase
      onClick={onClick}
      disabled={!onClick}
      sx={{
        display: "block",
        width: "100%",
        textAlign: "left",
        px: 3,
        py: 1.5,
        borderRadius: `${theme.layout.radius.control}px`,
        "&:hover": { bgcolor: "action.hover" },
        "&.Mui-focusVisible": {
          outline: `2px solid ${theme.palette.primary.main}`,
          outlineOffset: -2,
        },
      }}
    >
      <Typography noWrap sx={{ fontSize: 13, fontWeight: 600 }}>
        {primary}
      </Typography>
      {secondary && (
        <Typography noWrap sx={{ fontSize: 11.5, color: "text.secondary" }}>
          {secondary}
        </Typography>
      )}
    </ButtonBase>
  );
}

function Note({ children }: { children: string }) {
  return (
    <Typography sx={{ fontSize: 12.5, color: "text.secondary", px: 3, py: 1 }}>
      {children}
    </Typography>
  );
}

function Section({
  label,
  count,
  children,
}: {
  label: string;
  count?: number;
  children: ReactNode;
}) {
  return (
    <Box component="section" sx={{ pt: 3, pb: 1 }}>
      <SectionHeader label={label} count={count} />
      <Box sx={{ px: 1.5, pt: 0.5 }}>{children}</Box>
    </Box>
  );
}

export default function ModelsTaskGuide() {
  const theme = useTheme();
  const navigate = useNavigate();
  const { t, i18n } = useTranslation(["models", "datasets", "common"]);
  const {
    tasks,
    sessions,
    datasets,
    selectedDatasetId,
    getModelsForTask,
    focusedTaskName,
    setFocusedTaskName,
  } = useModelsSlice();
  const numbers = useMemo(
    () => new Intl.NumberFormat(i18n.language),
    [i18n.language],
  );
  const task = tasks.find((item) => item.name === focusedTaskName) ?? null;
  const preselected =
    datasets.find((dataset) => dataset.id === selectedDatasetId) ?? null;
  const checkedDatasets = useMemo(
    () => (task ? datasets : preselected ? [preselected] : []),
    [task, datasets, preselected],
  );
  const { typesById, loading: checkingTypes } =
    useDatasetColumnTypes(checkedDatasets);
  const [models, setModels] = useState<ModelComponent[] | null>(null);

  useEffect(() => {
    if (!task) {
      setModels(null);
      return undefined;
    }
    let cancelled = false;
    setModels(null);
    getModelsForTask(task.name)
      .then((result) => {
        if (!cancelled) setModels(result ?? []);
      })
      .catch(() => {
        if (!cancelled) setModels([]);
      });
    return () => {
      cancelled = true;
    };
  }, [task?.name, getModelsForTask]);

  const datasetById = useMemo(
    () => new Map(datasets.map((dataset) => [dataset.id, dataset])),
    [datasets],
  );

  const sessionLine = (session: ModelSession) => {
    const source = session.dataset_id
      ? datasetById.get(session.dataset_id)
      : undefined;
    return source
      ? t("models:label.sessionFromDataset", { name: source.name })
      : t("models:label.noDataset");
  };

  const datasetLine = (dataset: ModelsDataset) =>
    dataset.total_rows != null && dataset.total_columns != null
      ? t("datasets:label.rowsColumns", {
          rows: numbers.format(dataset.total_rows),
          columns: numbers.format(dataset.total_columns),
        })
      : "";

  const roleRequirement = (role: ColumnRole) => {
    const min = Number(role.min);
    const max = Number(role.max);
    const hasMin = Number.isFinite(min) && min > 0;
    const hasMax = Number.isFinite(max);
    const amount =
      hasMin && hasMax && min === max
        ? t("models:guide.exactly", { amount: min })
        : hasMin && hasMax
          ? t("models:guide.range", { min, max })
          : hasMin
            ? t("models:guide.atLeast", { amount: min })
            : t("models:guide.anyNumber");
    return `${
      role.required ? t("models:guide.required") : t("models:guide.optional")
    }, ${amount}`;
  };

  const openSession = (id: number) => navigate(`/app/models/sessions/${id}`);
  const openDataset = (id: number) => navigate(`/app/models/datasets/${id}`);
  const startSession = (name: string) =>
    navigate(`/app/models/sessions/new/${name}`);

  const recentSessions = [...sessions].sort(byRecent);

  const renderOverview = () => {
    const fittingTasks = preselected
      ? tasks.filter((item) => datasetFitsTask(typesById[preselected.id], item))
      : [];
    const steps = [1, 2, 3].map((index) => ({
      index,
      title: t(`models:guide.step${index}Title`),
      text: t(`models:guide.step${index}Text`),
    }));
    return (
      <>
        {preselected && (
          <Section
            label={t("models:guide.tasksForDataset", {
              name: preselected.name,
            })}
            count={checkingTypes ? undefined : fittingTasks.length}
          >
            {checkingTypes && !typesById[preselected.id] ? (
              <Typography
                sx={{ fontSize: 12.5, color: "text.secondary", px: 3, py: 1 }}
              >
                <LoadingText>{t("models:guide.checkingDatasets")}</LoadingText>
              </Typography>
            ) : fittingTasks.length === 0 ? (
              <Note>{t("models:guide.noTasksForDataset")}</Note>
            ) : (
              fittingTasks.map((item) => (
                <GuideRow
                  key={item.name}
                  primary={taskDisplayName(item)}
                  secondary={
                    item.description || item.metadata?.short_description
                  }
                  onClick={() => setFocusedTaskName(item.name)}
                />
              ))
            )}
          </Section>
        )}
        <Section label={t("models:guide.gettingStarted")}>
          <Box component="ol" sx={{ listStyle: "none", m: 0, p: 0 }}>
            {steps.map((step) => (
              <Box
                component="li"
                key={step.index}
                sx={{ display: "flex", gap: 2.5, px: 3, py: 1.5 }}
              >
                <Typography
                  sx={{
                    fontFamily: '"Geist Mono", monospace',
                    fontSize: 11.5,
                    fontWeight: 600,
                    color: "primary.main",
                    pt: 0.25,
                  }}
                >
                  {String(step.index).padStart(2, "0")}
                </Typography>
                <Box sx={{ minWidth: 0 }}>
                  <Typography sx={{ fontSize: 13, fontWeight: 600 }}>
                    {step.title}
                  </Typography>
                  <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
                    {step.text}
                  </Typography>
                </Box>
              </Box>
            ))}
          </Box>
        </Section>
        <Section
          label={t("models:guide.recentSessions")}
          count={sessions.length}
        >
          {recentSessions.length === 0 ? (
            <Note>{t("models:guide.noSessions")}</Note>
          ) : (
            recentSessions.slice(0, DATASET_LIMIT).map((session) => (
              <GuideRow
                key={session.id}
                primary={session.name}
                secondary={taskDisplayName(
                  tasks.find((item) => item.name === session.task_name),
                  session.task_name ?? "",
                )}
                onClick={() => openSession(session.id)}
              />
            ))
          )}
        </Section>
        <Typography
          sx={{ fontSize: 12, color: "text.secondary", px: 4.5, py: 3 }}
        >
          {t("models:guide.hint")}
        </Typography>
      </>
    );
  };

  const renderTask = (current: ModelTask) => {
    const Icon = iconByName(current.metadata?.icon);
    const roles = current.metadata?.column_roles ?? [];
    const fitting = datasets.filter((dataset) =>
      datasetFitsTask(typesById[dataset.id], current),
    );
    const taskSessions = sessions
      .filter((session) => session.task_name === current.name)
      .sort(byRecent);
    const preselectedFits = preselected
      ? datasetFitsTask(typesById[preselected.id], current)
      : null;
    const description =
      current.description || current.metadata?.short_description || "";
    return (
      <>
        <Box sx={{ px: 4.5, pt: 4, pb: 2 }}>
          <Box sx={{ display: "flex", alignItems: "center", gap: 2.5 }}>
            <Box sx={iconTileSx(theme, theme.palette.primary.main, 36)}>
              <Icon sx={{ fontSize: 19 }} />
            </Box>
            <Typography
              component="h3"
              sx={{ fontSize: 15, fontWeight: 700, minWidth: 0, flex: 1 }}
            >
              {taskDisplayName(current)}
            </Typography>
          </Box>
          <Box sx={{ mt: 2.5 }}>
            <TagChip
              label={
                isUnsupervised(current)
                  ? t("models:label.unsupervisedBadge")
                  : t("models:label.supervisedBadge")
              }
            />
          </Box>
          {description && (
            <Typography sx={{ fontSize: 13, color: "text.secondary", mt: 2.5 }}>
              {description}
            </Typography>
          )}
          {preselected && preselectedFits != null && !checkingTypes && (
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 1.5,
                mt: 2.5,
                fontSize: 12.5,
                color: preselectedFits ? "success.main" : "text.secondary",
              }}
            >
              <Box
                sx={{
                  width: 7,
                  height: 7,
                  borderRadius: "50%",
                  flexShrink: 0,
                  bgcolor: preselectedFits ? "success.main" : "text.disabled",
                }}
              />
              {preselectedFits
                ? t("models:guide.fits", { name: preselected.name })
                : t("models:guide.doesNotFit", { name: preselected.name })}
            </Box>
          )}
        </Box>

        {roles.length > 0 && (
          <Section label={t("models:guide.columnsNeeded")}>
            {roles.map((role) => (
              <Box key={role.name} sx={{ px: 3, py: 1.25 }}>
                <Box
                  sx={{
                    display: "flex",
                    alignItems: "baseline",
                    justifyContent: "space-between",
                    gap: 2,
                  }}
                >
                  <Typography sx={{ fontSize: 13, fontWeight: 600 }}>
                    {role.label || role.name}
                  </Typography>
                  <Typography
                    sx={{
                      fontSize: 11.5,
                      color: "text.secondary",
                      textAlign: "right",
                    }}
                  >
                    {roleRequirement(role)}
                  </Typography>
                </Box>
                {(role.types ?? []).length > 0 && (
                  <Box
                    sx={{ display: "flex", flexWrap: "wrap", gap: 1, mt: 1 }}
                  >
                    {(role.types ?? []).map((type) => (
                      <TagChip
                        key={type}
                        label={getColumnTypeLabel(
                          type,
                          t as unknown as TFunction,
                        )}
                        marker={getColorByColumnType(type, theme)}
                      />
                    ))}
                  </Box>
                )}
              </Box>
            ))}
          </Section>
        )}

        <Section
          label={t("models:guide.datasetsThatFit")}
          count={checkingTypes ? undefined : fitting.length}
        >
          {checkingTypes && fitting.length === 0 ? (
            <Typography
              sx={{ fontSize: 12.5, color: "text.secondary", px: 3, py: 1 }}
            >
              <LoadingText>{t("models:guide.checkingDatasets")}</LoadingText>
            </Typography>
          ) : fitting.length === 0 ? (
            <Note>{t("models:guide.noDatasetsFit")}</Note>
          ) : (
            <>
              {fitting.slice(0, DATASET_LIMIT).map((dataset) => (
                <GuideRow
                  key={dataset.id}
                  primary={dataset.name}
                  secondary={datasetLine(dataset)}
                  onClick={() => openDataset(dataset.id)}
                />
              ))}
              {fitting.length > DATASET_LIMIT && (
                <Note>
                  {t("models:guide.moreItems", {
                    amount: fitting.length - DATASET_LIMIT,
                  })}
                </Note>
              )}
            </>
          )}
        </Section>

        <Section
          label={t("models:guide.sessionsForTask")}
          count={taskSessions.length}
        >
          {taskSessions.length === 0 ? (
            <Note>{t("models:guide.noSessionsForTask")}</Note>
          ) : (
            <>
              {taskSessions.slice(0, SESSION_LIMIT).map((session) => (
                <GuideRow
                  key={session.id}
                  primary={session.name}
                  secondary={sessionLine(session)}
                  onClick={() => openSession(session.id)}
                />
              ))}
              {taskSessions.length > SESSION_LIMIT && (
                <Note>
                  {t("models:guide.moreItems", {
                    amount: taskSessions.length - SESSION_LIMIT,
                  })}
                </Note>
              )}
            </>
          )}
        </Section>

        <Section label={t("models:guide.models")} count={models?.length}>
          {models == null ? (
            <Typography
              sx={{ fontSize: 12.5, color: "text.secondary", px: 3, py: 1 }}
            >
              <LoadingText>{t("models:guide.loadingModels")}</LoadingText>
            </Typography>
          ) : models.length === 0 ? (
            <Note>{t("models:guide.noModels")}</Note>
          ) : (
            <Box component="ul" sx={{ listStyle: "none", m: 0, p: 0 }}>
              {models.slice(0, MODEL_LIMIT).map((model) => (
                <GuideModelRow key={model.name} model={model} />
              ))}
              {models.length > MODEL_LIMIT && (
                <Box component="li">
                  <Note>
                    {t("models:guide.moreItems", {
                      amount: models.length - MODEL_LIMIT,
                    })}
                  </Note>
                </Box>
              )}
            </Box>
          )}
        </Section>
      </>
    );
  };

  return (
    <SideBar>
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          minHeight: 0,
        }}
      >
        <RightBarHeader
          title={t("models:guide.title")}
          Icon={MenuBookOutlinedIcon}
          actions={
            task ? (
              <Tooltip title={t("models:guide.overview")}>
                <IconButton
                  size="small"
                  aria-label={t("models:guide.overview")}
                  onClick={() => setFocusedTaskName(null)}
                  sx={{
                    color: "text.secondary",
                    borderRadius: `${theme.layout.radius.control}px`,
                  }}
                >
                  <CloseIcon fontSize="small" />
                </IconButton>
              </Tooltip>
            ) : null
          }
        />
        <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", pb: 3 }}>
          {task ? renderTask(task) : renderOverview()}
        </Box>
        {task && (
          <Box
            sx={{
              flexShrink: 0,
              px: 4.5,
              py: 3,
              borderTop: `1px solid ${theme.palette.divider}`,
            }}
          >
            <Box
              component="button"
              type="button"
              onClick={() => startSession(task.name)}
              sx={[
                dashButtonSx(theme, "primary"),
                { width: "100%", justifyContent: "center" },
              ]}
            >
              <PlayArrowRoundedIcon />
              {t("models:guide.startSession")}
            </Box>
          </Box>
        )}
      </Box>
    </SideBar>
  );
}
