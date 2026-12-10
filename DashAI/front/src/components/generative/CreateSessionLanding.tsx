import { useMemo, type ComponentType } from "react";
import { Box, Typography } from "@mui/material";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useTourContext as useTourContextJs } from "../tour/TourProvider";
import EntryCard from "../shared/EntryCard";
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
  const navigate = useNavigate();
  const tourContext = useTourContext();
  const { t } = useTranslation(["generative", "models"]);
  const { workflows, sessions } = useGenerativeSlice();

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
          <EntryCard
            key={option.name}
            dataTour={
              option.name === INFERENCE_WORKFLOW_NAME
                ? "create-session-landing"
                : undefined
            }
            onClick={() => open(option.name)}
            Icon={option.Icon}
            title={option.label}
            description={option.description}
            descriptionLines={null}
            meta={
              <Box
                component="span"
                sx={{ fontFamily: '"Geist Mono", monospace' }}
              >
                {t("models:taskSelect.sessionCount", { count: option.count })}
              </Box>
            }
          />
        ))}
      </Box>
    </Box>
  );
}
