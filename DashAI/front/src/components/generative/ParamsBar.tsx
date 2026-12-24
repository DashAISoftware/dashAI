import { useEffect, useMemo, useRef, useState } from "react";
import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import TuneRoundedIcon from "@mui/icons-material/TuneRounded";
import { useFormik } from "formik";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import RightBarEmpty from "../threeSectionLayout/panelContainers/RightBarEmpty";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import { dashButtonSx } from "../../styles/dashButton";
import {
  getGenerativeSession,
  getRelatedComponents,
  updateGenerativeSessionParams,
} from "../../api/generativeTask";
import { useTourContext as useTourContextJs } from "../tour/TourProvider";
import {
  buildYupSchema,
  preprocessSchema,
  type SchemaProperties,
} from "./utils";
import ParamsFields from "./ParamsFields";
import ParameterErrorsAlert, {
  getParameterErrorMessages,
  getParameterErrors,
  type ParameterError,
} from "./ParameterErrorsAlert";
import {
  useGenerativeSlice,
  type GenerativeComponent,
} from "./generativeTypes";

interface TourSlice {
  run?: boolean;
  steps?: { target?: string }[];
  stepIndex?: number;
  nextStep?: () => void;
}

const useTourContext = useTourContextJs as unknown as () => TourSlice | null;

const PARAMS_FORM_ID = "generative-params-form";

export default function ParamsBar() {
  const theme = useTheme();
  const { t } = useTranslation(["generative", "common"]);
  const { selectedSessionId, paramsVersion, setParamsVersion } =
    useGenerativeSlice();
  const { enqueueSnackbar } = useSnackbar();
  const tourContext = useTourContext();
  const advancedTour = useRef(false);
  const [parameters, setParameters] = useState<Record<string, unknown>>({});
  const [model, setModel] = useState<GenerativeComponent | null>(null);
  const [parameterErrors, setParameterErrors] = useState<ParameterError[]>([]);

  useEffect(() => setParameterErrors([]), [selectedSessionId]);

  useEffect(() => {
    if (!selectedSessionId) return undefined;
    let cancelled = false;
    getGenerativeSession(selectedSessionId)
      .then((session) => {
        if (cancelled) return;
        setParameters((session.parameters ?? {}) as Record<string, unknown>);
        return getRelatedComponents(session.task_name).then((components) => {
          if (cancelled) return;
          const match = (components as unknown as GenerativeComponent[]).find(
            (component) => component.name === session.model_name,
          );
          if (match?.schema) setModel(match);
        });
      })
      .catch((error: unknown) =>
        console.error("Failed to load the session parameters:", error),
      );
    return () => {
      cancelled = true;
    };
  }, [selectedSessionId, paramsVersion, t]);

  const properties = useMemo(
    () =>
      model?.schema?.properties
        ? preprocessSchema(model.schema.properties as SchemaProperties)
        : {},
    [model],
  );
  const validationSchema = useMemo(
    () =>
      Object.keys(properties).length > 0 ? buildYupSchema(properties) : null,
    [properties],
  );

  const advanceTour = () => {
    const target = tourContext?.steps?.[tourContext.stepIndex ?? 0]?.target;
    if (
      !tourContext?.run ||
      target !== '[data-tour="parameters-right-panel"]' ||
      advancedTour.current
    )
      return;
    advancedTour.current = true;
    const waitForChat = () => {
      if (document.querySelector('[data-tour="chat-input"]'))
        setTimeout(() => tourContext.nextStep?.(), 100);
      else setTimeout(waitForChat, 100);
    };
    setTimeout(waitForChat, 100);
  };

  const formik = useFormik<Record<string, unknown>>({
    initialValues: parameters,
    validationSchema,
    enableReinitialize: true,
    onSubmit: async (values) => {
      if (!selectedSessionId) return;
      setParameterErrors([]);
      try {
        const updated = await updateGenerativeSessionParams(
          selectedSessionId,
          values,
        );
        setParameters((updated.parameters ?? {}) as Record<string, unknown>);
        setParamsVersion((previous) => previous + 1);
        advanceTour();
      } catch (error) {
        const errors = getParameterErrors(error);
        if (getParameterErrorMessages(t, errors, properties).length) {
          setParameterErrors(errors);
          return;
        }
        console.error("Failed to update session parameters:", error);
        enqueueSnackbar(t("generative:error.failedToUpdateSession"), {
          variant: "error",
        });
      }
    },
  });

  return (
    <SideBar data-tour="parameters-right-panel">
      <RightBarHeader
        title={t("common:modelParameters")}
        Icon={TuneRoundedIcon}
      />
      {selectedSessionId ? (
        <Box
          component="form"
          id={PARAMS_FORM_ID}
          noValidate
          onSubmit={formik.handleSubmit}
          sx={{
            flex: 1,
            minHeight: 0,
            display: "flex",
            flexDirection: "column",
          }}
        >
          <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", pb: 3 }}>
            <ParamsFields
              component={model?.name}
              properties={properties}
              formik={formik}
            />
          </Box>
          <Box
            sx={{
              flexShrink: 0,
              display: "flex",
              flexDirection: "column",
              alignItems: "flex-end",
              gap: 3,
              px: 3,
              py: 3,
              borderTop: `1px solid ${theme.palette.divider}`,
            }}
          >
            <ParameterErrorsAlert
              title={t("generative:error.failedToUpdateSession")}
              errors={parameterErrors}
              properties={properties}
              onClose={() => setParameterErrors([])}
              sx={{ alignSelf: "stretch", maxHeight: 220, overflowY: "auto" }}
            />
            <Box
              component="button"
              type="submit"
              disabled={!formik.dirty || formik.isSubmitting}
              sx={dashButtonSx(theme, "primary")}
            >
              {t("common:update")}
            </Box>
          </Box>
        </Box>
      ) : (
        <RightBarEmpty>
          {t("generative:label.selectSessionToViewParameters")}
        </RightBarEmpty>
      )}
    </SideBar>
  );
}
