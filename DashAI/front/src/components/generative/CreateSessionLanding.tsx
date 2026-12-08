import { useMemo, type ComponentType } from "react";
import { Box, ButtonBase, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useTourContext as useTourContextJs } from "../tour/TourProvider";
import { iconTileSx } from "../../styles/surfaces";
import {
  WORKFLOW_ENTRY_POINTS as WORKFLOW_ENTRY_POINTS_JS,
  newSessionRouteFor as newSessionRouteForJs,
} from "./workflowEntryPoints";
import { INFERENCE_WORKFLOW_NAME } from "../../constants/generativeWorkflows";
import { componentLabel } from "./utils";
import { useGenerativeSlice } from "./generativeTypes";

interface TourSlice {
  run?: boolean;
  nextStep?: () => void;
}

const useTourContext = useTourContextJs as unknown as () => TourSlice | null;
const WORKFLOW_ENTRY_POINTS = WORKFLOW_ENTRY_POINTS_JS as unknown as Record<
  string,
  { Icon: ComponentType<SvgIconProps> }
>;
const newSessionRouteFor = newSessionRouteForJs as unknown as (
  name: string,
) => string | null;

export default function CreateSessionLanding() {
  const theme = useTheme();
  const navigate = useNavigate();
  const tourContext = useTourContext();
  const { t } = useTranslation(["generative", "models"]);
  const { workflows, sessions } = useGenerativeSlice();
  const { radius, motion } = theme.layout;
  const tone = theme.palette.primary.main;

  const options = useMemo(
    () =>
      (workflows ?? [])
        .filter((workflow) => WORKFLOW_ENTRY_POINTS[workflow.name])
        .map((workflow) => ({
          name: workflow.name,
          label: componentLabel(workflow),
          description: workflow.description || "",
          Icon: WORKFLOW_ENTRY_POINTS[workflow.name].Icon,
          count: (sessions ?? []).filter(
            (session) => session.workflow_name === workflow.name,
          ).length,
        })),
    [workflows, sessions],
  );

  const open = (name: string) => {
    const route = newSessionRouteFor(name);
    if (!route) return;
    if (tourContext?.run) tourContext.nextStep?.();
    navigate(route);
  };

  return (
    <Box sx={{ px: 6, pt: 6, pb: 8, maxWidth: 1240 }}>
      <Typography
        component="h1"
        sx={{ fontSize: 24, fontWeight: 700, letterSpacing: "-0.01em" }}
      >
        {t("generative:label.generativeModule")}
      </Typography>
      <Typography
        sx={{ color: "text.secondary", fontSize: 14, mt: 1.5, maxWidth: 760 }}
      >
        {t("generative:label.createNewSessionDescription")}
      </Typography>

      <Box
        sx={{
          mt: 6,
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))",
          gap: 3,
        }}
      >
        {options.map((option) => (
          <ButtonBase
            key={option.name}
            data-tour={
              option.name === INFERENCE_WORKFLOW_NAME
                ? "create-session-landing"
                : undefined
            }
            onClick={() => open(option.name)}
            sx={{
              display: "grid",
              gridTemplateColumns: "auto minmax(0, 1fr) auto",
              alignItems: "start",
              columnGap: 3.5,
              textAlign: "left",
              p: 4.5,
              borderRadius: `${radius.surface}px`,
              border: `1px solid ${theme.palette.ui.borderMed}`,
              bgcolor: "background.paper",
              transition: `border-color ${motion.base} ${motion.easing}, transform ${motion.base} ${motion.easing}, box-shadow ${motion.base} ${motion.easing}`,
              "&:hover": {
                transform: "translateY(-2px)",
                borderColor: alpha(theme.palette.primary.main, 0.55),
                boxShadow: `0 12px 26px -16px ${alpha(
                  theme.palette.primary.dark,
                  theme.palette.mode === "dark" ? 0.9 : 0.45,
                )}`,
              },
              "&:hover .workflow-chevron": { color: "primary.main" },
              "&:focus-visible": {
                outline: `2px solid ${theme.palette.primary.main}`,
                outlineOffset: 2,
              },
            }}
          >
            <Box sx={iconTileSx(theme, tone, 40)}>
              <option.Icon sx={{ fontSize: 21 }} />
            </Box>
            <Box sx={{ minWidth: 0 }}>
              <Typography sx={{ fontSize: 15.5, fontWeight: 700 }}>
                {option.label}
              </Typography>
              <Typography
                sx={{
                  fontSize: 13,
                  color: "text.secondary",
                  mt: 0.75,
                }}
              >
                {option.description}
              </Typography>
              <Typography
                sx={{
                  mt: 2.5,
                  fontSize: 12,
                  color: "text.secondary",
                  fontFamily: '"Geist Mono", monospace',
                }}
              >
                {t("models:taskSelect.sessionCount", { count: option.count })}
              </Typography>
            </Box>
            <ChevronRightIcon
              className="workflow-chevron"
              sx={{ color: "text.disabled", alignSelf: "center" }}
            />
          </ButtonBase>
        ))}
      </Box>
    </Box>
  );
}
