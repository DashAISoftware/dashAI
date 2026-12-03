import { useMemo, useState, type ComponentType, type ReactNode } from "react";
import { Box, ButtonBase, Skeleton, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import WarningAmberOutlinedIcon from "@mui/icons-material/WarningAmberOutlined";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import { useTranslation } from "react-i18next";
import BackCrumb from "../shared/BackCrumb";
import LeftBarSearch from "../threeSectionLayout/LeftBarSearch";
import { iconTileSx } from "../../styles/surfaces";
import { dashButtonSx } from "../../styles/dashButton";
import { iconByName as iconByNameJs } from "./model/ModelIcon";
import {
  isUnsupervised,
  taskDisplayName,
  type ModelTask,
  type ModelsDataset,
} from "./modelsTypes";

const iconByName = iconByNameJs as unknown as (
  name?: string,
) => ComponentType<SvgIconProps>;

interface CrumbItem {
  label: string;
  onClick?: () => void;
}

interface ModelsTaskSelectionProps {
  title: string;
  subtitle: string;
  tasks: ModelTask[];
  loading: boolean;
  sessionCounts: Record<string, number>;
  focusedTaskName: string | null;
  onFocusTask: (name: string) => void;
  onStart: (name: string) => void;
  onRetry: () => void;
  crumb?: { items: CrumbItem[]; onBack: () => void } | null;
  showNoDatasets?: boolean;
  onGoToDatasets?: () => void;
  preselectedDataset?: ModelsDataset | null;
  fitsPreselected?: (task: ModelTask) => boolean | null;
}

function Callout({
  tone,
  Icon,
  title,
  children,
}: {
  tone: string;
  Icon: ComponentType<SvgIconProps>;
  title: string;
  children: ReactNode;
}) {
  const theme = useTheme();
  return (
    <Box
      role="status"
      sx={{
        display: "flex",
        alignItems: "flex-start",
        gap: 3,
        px: 4,
        py: 3.5,
        mt: 5,
        borderRadius: `${theme.layout.radius.surface}px`,
        bgcolor: alpha(tone, theme.palette.mode === "dark" ? 0.12 : 0.07),
        border: `1px solid ${alpha(tone, 0.35)}`,
      }}
    >
      <Icon sx={{ fontSize: 20, color: tone, mt: 0.25 }} />
      <Box sx={{ minWidth: 0, flex: 1 }}>
        <Typography sx={{ fontSize: 14, fontWeight: 700 }}>{title}</Typography>
        {children}
      </Box>
    </Box>
  );
}

export default function ModelsTaskSelection({
  title,
  subtitle,
  tasks,
  loading,
  sessionCounts,
  focusedTaskName,
  onFocusTask,
  onStart,
  onRetry,
  crumb = null,
  showNoDatasets = false,
  onGoToDatasets,
  preselectedDataset = null,
  fitsPreselected,
}: ModelsTaskSelectionProps) {
  const theme = useTheme();
  const { t } = useTranslation(["models", "datasets", "common"]);
  const { radius, motion } = theme.layout;
  const tone = theme.palette.primary.main;
  const [query, setQuery] = useState("");
  const shownTasks = useMemo(() => {
    const tokens = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (!tokens.length) return tasks;
    return tasks.filter((task) => {
      const text = [
        task.display_name,
        task.name,
        task.description,
        task.metadata?.short_description,
      ]
        .filter((part): part is string => typeof part === "string")
        .join(" ")
        .toLowerCase();
      return tokens.every((token) => text.includes(token));
    });
  }, [tasks, query]);

  return (
    <Box sx={{ px: 6, pt: crumb ? 3 : 6, pb: 8, maxWidth: 1240 }}>
      {crumb && <BackCrumb items={crumb.items} onBack={crumb.onBack} />}
      <Typography
        component="h1"
        sx={{
          fontSize: 24,
          fontWeight: 700,
          letterSpacing: "-0.01em",
          mt: crumb ? 3 : 0,
        }}
      >
        {title}
      </Typography>
      <Typography
        sx={{ color: "text.secondary", fontSize: 14, mt: 1.5, maxWidth: 760 }}
      >
        {subtitle}
      </Typography>

      {showNoDatasets && (
        <Callout
          tone={theme.palette.warning.main}
          Icon={WarningAmberOutlinedIcon}
          title={t("datasets:label.noDatasetsAvailable")}
        >
          <Typography sx={{ fontSize: 13, color: "text.secondary", mt: 0.5 }}>
            {t("datasets:label.uploadDatasetBeforeCreatingSession")}
          </Typography>
          {onGoToDatasets && (
            <Box
              component="button"
              type="button"
              onClick={onGoToDatasets}
              sx={[dashButtonSx(theme, "secondary"), { mt: 2.5 }]}
            >
              {t("datasets:button.goToDatasets")}
            </Box>
          )}
        </Callout>
      )}

      {!loading && tasks.length === 0 && (
        <Callout
          tone={theme.palette.error.main}
          Icon={ErrorOutlineIcon}
          title={t("models:taskSelect.emptyTitle")}
        >
          <Typography sx={{ fontSize: 13, color: "text.secondary", mt: 0.5 }}>
            {t("models:taskSelect.emptyText")}
          </Typography>
          <Box
            component="button"
            type="button"
            onClick={onRetry}
            sx={[dashButtonSx(theme, "secondary"), { mt: 2.5 }]}
          >
            {t("models:taskSelect.retry")}
          </Box>
        </Callout>
      )}

      {!loading && tasks.length > 0 && (
        <Box sx={{ mt: 4, mx: -3, maxWidth: 460 }}>
          <LeftBarSearch
            placeholder={t("models:taskSelect.search")}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </Box>
      )}

      {!loading && tasks.length > 0 && shownTasks.length === 0 && (
        <Typography sx={{ mt: 4, fontSize: 13, color: "text.secondary" }}>
          {t("models:taskSelect.noMatches")}
        </Typography>
      )}

      <Box
        aria-busy={loading}
        sx={{
          mt: !loading && tasks.length > 0 ? 2 : 6,
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))",
          gap: 3,
        }}
      >
        {loading &&
          Array.from({ length: 6 }).map((_, index) => (
            <Skeleton
              key={index}
              variant="rounded"
              height={132}
              sx={{ borderRadius: `${radius.sheet - 2}px` }}
            />
          ))}
        {!loading &&
          shownTasks.map((task) => {
            const Icon = iconByName(task.metadata?.icon);
            const active = task.name === focusedTaskName;
            const count = sessionCounts[task.name] ?? 0;
            const fits = preselectedDataset ? fitsPreselected?.(task) : null;
            const description =
              task.description || task.metadata?.short_description || "";
            return (
              <ButtonBase
                key={task.name}
                data-tour="task-selection"
                onClick={() => onStart(task.name)}
                onMouseEnter={() => onFocusTask(task.name)}
                onFocus={() => onFocusTask(task.name)}
                sx={{
                  display: "grid",
                  gridTemplateColumns: "auto minmax(0, 1fr) auto",
                  alignItems: "start",
                  columnGap: 3.5,
                  textAlign: "left",
                  p: 4.5,
                  borderRadius: `${radius.sheet - 2}px`,
                  border: `1px solid ${
                    active
                      ? alpha(theme.palette.primary.main, 0.55)
                      : theme.palette.ui.borderMed
                  }`,
                  bgcolor: active
                    ? alpha(
                        theme.palette.primary.main,
                        theme.palette.mode === "dark" ? 0.08 : 0.035,
                      )
                    : "background.paper",
                  transition: `border-color ${motion.base} ${motion.easing}, transform ${motion.base} ${motion.easing}, box-shadow ${motion.base} ${motion.easing}`,
                  "&:hover": {
                    transform: "translateY(-2px)",
                    boxShadow: `0 12px 26px -16px ${alpha(
                      theme.palette.primary.dark,
                      theme.palette.mode === "dark" ? 0.9 : 0.45,
                    )}`,
                  },
                  "&:hover .task-chevron": { color: "primary.main" },
                  "&:focus-visible": {
                    outline: `2px solid ${theme.palette.primary.main}`,
                    outlineOffset: 2,
                  },
                }}
              >
                <Box sx={iconTileSx(theme, tone, 40)}>
                  <Icon sx={{ fontSize: 21 }} />
                </Box>
                <Box sx={{ minWidth: 0 }}>
                  <Typography sx={{ fontSize: 15.5, fontWeight: 700 }}>
                    {taskDisplayName(task)}
                  </Typography>
                  <Typography
                    sx={{
                      fontSize: 13,
                      color: "text.secondary",
                      mt: 0.75,
                      display: "-webkit-box",
                      WebkitLineClamp: 2,
                      WebkitBoxOrient: "vertical",
                      overflow: "hidden",
                    }}
                  >
                    {description}
                  </Typography>
                  <Box
                    sx={{
                      display: "flex",
                      flexWrap: "wrap",
                      alignItems: "center",
                      columnGap: 3,
                      rowGap: 1,
                      mt: 2.5,
                      fontSize: 12,
                      color: "text.secondary",
                    }}
                  >
                    <Box component="span" sx={{ fontWeight: 600 }}>
                      {isUnsupervised(task)
                        ? t("models:label.unsupervisedBadge")
                        : t("models:label.supervisedBadge")}
                    </Box>
                    <Box
                      component="span"
                      sx={{ fontFamily: '"Geist Mono", monospace' }}
                    >
                      {t("models:taskSelect.sessionCount", { count })}
                    </Box>
                    {fits != null && (
                      <Box
                        component="span"
                        sx={{
                          display: "inline-flex",
                          alignItems: "center",
                          gap: 1,
                          color: fits ? "success.main" : "text.secondary",
                        }}
                      >
                        <Box
                          component="span"
                          sx={{
                            width: 7,
                            height: 7,
                            borderRadius: "50%",
                            bgcolor: fits ? "success.main" : "text.disabled",
                          }}
                        />
                        {fits
                          ? t("models:taskSelect.fits", {
                              name: preselectedDataset?.name,
                            })
                          : t("models:taskSelect.doesNotFit")}
                      </Box>
                    )}
                  </Box>
                </Box>
                <ChevronRightIcon
                  className="task-chevron"
                  sx={{ color: "text.disabled", alignSelf: "center" }}
                />
              </ButtonBase>
            );
          })}
      </Box>
    </Box>
  );
}
