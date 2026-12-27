import { useCallback, useEffect } from "react";
import { Box, TextField, Typography } from "@mui/material";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import type { FormikProps } from "formik";
import ComponentSelector from "../custom/ComponentSelector";
import {
  getComponentCredentialState,
  useCredentialStatuses,
  type PickableComponent,
} from "../custom/componentTypes";
import BackCrumb, { type CrumbItem } from "../shared/BackCrumb";
import FormSchemaFieldCard from "../shared/FormSchemaFieldCard";
import LoadingText from "../shared/LoadingText";
import StepperNavigationFooter from "../shared/StepperNavigationFooter";
import SessionSteps from "../models/sessionConfig/SessionSteps";
import { useTourContext as useTourContextJs } from "../tour/TourProvider";
import { useCreateSession as useCreateSessionJs } from "./CreateSessionContext";
import { componentLabel } from "./utils";
import ParameterErrorsAlert, {
  type ParameterError,
} from "./ParameterErrorsAlert";
import LoadingMark from "../shared/logo/LoadingMark";

interface TourSlice {
  run?: boolean;
  steps?: { target?: string }[];
  stepIndex: number;
  nextStep: () => void;
  resumeAtStep: (index: number) => void;
}

interface SessionFormValues {
  name: string;
  description: string;
  [key: string]: unknown;
}

export interface CreateSessionSlice {
  step: number;
  models: PickableComponent[];
  loadingModels: boolean;
  markModelDownloaded: (name: string, isDownloaded: boolean) => void;
  selectedModel: PickableComponent | null;
  handleSelectModel: (model: PickableComponent) => void;
  formik: FormikProps<SessionFormValues>;
  processedProperties: Record<string, unknown>;
  submitting: boolean;
  parameterErrors: ParameterError[];
  clearParameterErrors: () => void;
  handleNext: () => void;
  handleBack: () => void;
  handleCreate: () => void;
}

const useTourContext = useTourContextJs as unknown as () => TourSlice | null;
export const useCreateSession =
  useCreateSessionJs as unknown as () => CreateSessionSlice;

const TOUR_TARGET = (name: string) => `[data-tour="${name}"]`;

export default function CreateSessionCenter() {
  const { t } = useTranslation(["generative", "models", "common"]);
  const navigate = useNavigate();
  const tourContext = useTourContext();
  const {
    step,
    models,
    loadingModels,
    markModelDownloaded,
    selectedModel,
    handleSelectModel,
    formik,
    submitting,
    processedProperties,
    parameterErrors,
    clearParameterErrors,
    handleNext,
    handleBack,
    handleCreate,
  } = useCreateSession();

  const currentTourTarget = () =>
    tourContext?.steps?.[tourContext.stepIndex]?.target;

  useEffect(() => {
    if (!tourContext?.run) return;
    if (currentTourTarget() === TOUR_TARGET("task-gallery"))
      tourContext.resumeAtStep(tourContext.stepIndex);
  }, []);

  useEffect(() => {
    if (!tourContext?.run) return;
    const target = currentTourTarget();
    if (
      target === TOUR_TARGET("session-config") ||
      target === TOUR_TARGET("model-parameters")
    )
      tourContext.resumeAtStep(tourContext.stepIndex);
  }, [step]);

  const selectedState =
    models.find((model) => model.name === selectedModel?.name) ?? selectedModel;

  const { statuses, loaded } = useCredentialStatuses();
  const isModelUsable = useCallback(
    (model: PickableComponent | null) =>
      !(Boolean(model?.metadata?.requires_download) && !model?.downloaded) &&
      !getComponentCredentialState(
        model ?? ({ name: "" } as PickableComponent),
        statuses,
        loaded,
      ).locked,
    [statuses, loaded],
  );
  const selectedUsable = isModelUsable(selectedState);

  const onSelect = useCallback(
    (model: PickableComponent) => {
      handleSelectModel(model);
      if (tourContext?.run && isModelUsable(model)) tourContext.nextStep();
    },
    [handleSelectModel, tourContext, isModelUsable],
  );

  useEffect(() => {
    if (!tourContext?.run || !selectedModel || !selectedUsable) return;
    if (currentTourTarget() === TOUR_TARGET("model-card-qwen"))
      tourContext.nextStep();
  }, [selectedUsable]);

  const onNext = () => {
    if (tourContext?.run) tourContext.nextStep();
    handleNext();
  };

  const canGoNext = Boolean(selectedModel) && selectedUsable;
  const canCreate =
    Boolean(selectedModel) &&
    selectedUsable &&
    Boolean(formik.values.name?.trim()) &&
    !submitting;

  const crumbs: CrumbItem[] = [
    {
      label: t("common:generative"),
      onClick: () => navigate("/app/generative"),
    },
    step === 0
      ? { label: t("generative:create.crumb") }
      : {
          label: t("generative:create.crumb"),
          onClick: () => navigate("/app/generative/sessions/new"),
        },
  ];
  if (step === 1 && selectedModel)
    crumbs.push({ label: componentLabel(selectedModel) });

  const nameError = Boolean(formik.touched.name && formik.errors.name);

  return (
    <Box
      data-tour="task-gallery"
      sx={{
        display: "flex",
        flexDirection: "column",
        height: "100%",
        width: "100%",
        minHeight: 0,
        px: 4,
        pt: 4,
      }}
    >
      <BackCrumb items={crumbs} />
      <Box
        sx={{
          mb: 4,
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "space-between",
          gap: 3,
          flexWrap: "wrap",
        }}
      >
        <Box sx={{ minWidth: 0, flex: "1 1 320px" }}>
          <Typography component="h1" variant="h2">
            {step === 0
              ? t("generative:label.selectModel")
              : t("generative:label.configureSession")}
          </Typography>
          <Typography
            variant="subtitle1"
            sx={{ color: "text.secondary", mt: 0.5 }}
          >
            {step === 0
              ? t("generative:label.pickAModelGroupedByTask")
              : t("generative:label.nameAndDescribeYourSession")}
          </Typography>
        </Box>
        <SessionSteps
          steps={[
            { key: "model", label: t("generative:create.stepModel") },
            { key: "session", label: t("generative:create.stepSession") },
          ]}
          current={step}
        />
      </Box>

      <Box
        data-tour={step === 1 ? "session-config" : undefined}
        sx={{
          flex: 1,
          minHeight: 0,
          display: "flex",
          flexDirection: "column",
          overflowY: "auto",
          pb: 2,
        }}
      >
        {step === 0 && loadingModels && (
          <Box
            sx={{
              flex: 1,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 2,
              color: "text.secondary",
            }}
          >
            <LoadingMark />
            <Typography variant="subtitle2">
              <LoadingText>{t("common:loading")}</LoadingText>
            </Typography>
          </Box>
        )}
        {step === 0 && !loadingModels && (
          <ComponentSelector
            components={models}
            selected={selectedModel}
            onSelect={onSelect}
            onDownloadChange={(model, isDownloaded) =>
              markModelDownloaded(model.name, isDownloaded)
            }
            categoryKey="task_display_name"
            searchPlaceholder={t("generative:label.searchModels")}
            tourDataFor={tourContext?.run ? "model-card-qwen" : null}
            tourDataMatchFn={(component) =>
              component.name.toLowerCase().includes("qwen")
            }
          />
        )}
        {step === 1 && (
          <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
            <FormSchemaFieldCard
              label={t("generative:label.sessionName")}
              description={t("generative:create.nameHint")}
            >
              <TextField
                fullWidth
                size="small"
                name="name"
                value={formik.values.name || ""}
                onChange={formik.handleChange}
                onBlur={formik.handleBlur}
                error={nameError}
                helperText={nameError ? String(formik.errors.name) : ""}
                slotProps={{
                  htmlInput: {
                    "aria-label": t("generative:label.sessionName"),
                  },
                }}
              />
            </FormSchemaFieldCard>
            <FormSchemaFieldCard
              label={t("generative:label.sessionDescription")}
              description={t("generative:create.descriptionHint")}
            >
              <TextField
                fullWidth
                multiline
                minRows={3}
                size="small"
                name="description"
                placeholder={t("generative:create.descriptionPlaceholder")}
                value={formik.values.description || ""}
                onChange={formik.handleChange}
                onBlur={formik.handleBlur}
                slotProps={{
                  htmlInput: {
                    "aria-label": t("generative:label.sessionDescription"),
                  },
                }}
              />
            </FormSchemaFieldCard>
          </Box>
        )}
      </Box>

      {step === 1 && (
        <ParameterErrorsAlert
          title={t("generative:error.failedToCreateSession")}
          errors={parameterErrors}
          properties={processedProperties}
          onClose={clearParameterErrors}
          sx={{ mb: 3, flexShrink: 0 }}
        />
      )}

      <StepperNavigationFooter
        bottomGap
        onBack={handleBack}
        onNext={step === 0 ? onNext : handleCreate}
        backDisabled={submitting}
        nextDisabled={step === 0 ? !canGoNext : !canCreate}
        nextLabel={
          step === 0 ? t("common:next") : t("generative:button.createSession")
        }
        loading={submitting}
        variant={step === 0 ? "next" : "save"}
        nextDataTour={
          tourContext?.run
            ? step === 0
              ? "create-session-next"
              : "create-session-button"
            : null
        }
      />
    </Box>
  );
}
