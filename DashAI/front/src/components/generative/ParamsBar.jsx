import { useEffect, useState, useRef } from "react";
import { Box, Typography, Button, IconButton } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useFormik } from "formik";
import { useSnackbar } from "notistack";
import FormSchemaRenderFields from "../shared/FormSchemaRenderFields";
import HistoryIcon from "@mui/icons-material/History";
import ParameterHistoryModal from "./SessionHistoryModal";
import { getHistoryBySessionId } from "../../api/session";
import {
  getGenerativeSession,
  getRelatedComponents,
  updateGenerativeSessionParams,
} from "../../api/generativeTask";
import { preprocessSchema, buildYupSchema } from "./utils";
import {
  getParameterErrorMessages,
  getParameterErrors,
} from "./parameterErrors";
import ParameterErrorsAlert from "./ParameterErrorsAlert";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import { useTranslation } from "react-i18next";
import { useGenerative } from "./GenerativeContext";
import { useTourContext } from "../tour/TourProvider";

export default function ParamsBar({ onToggle }) {
  const {
    selectedSessionId,
    selectedTaskName: taskName,
    paramsVersion,
    setParamsVersion,
  } = useGenerative();
  const [parameters, setParameters] = useState({});
  const [historyInfoVisible, setHistoryInfoVisible] = useState(false);
  const [history, setHistory] = useState([]);

  const [selectedModel, setSelectedModel] = useState(null);
  const [validationSchema, setValidationSchema] = useState(null);
  const [parameterErrors, setParameterErrors] = useState([]);
  const { t } = useTranslation(["generative", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const tourContext = useTourContext();
  const hasAdvancedTourRef = useRef(false);

  useEffect(() => {
    setParameterErrors([]);
  }, [selectedSessionId]);

  const getHistory = () => {
    getHistoryBySessionId(selectedSessionId).then((response) => {
      setHistory(response);
    });
  };

  useEffect(() => {
    if (!selectedSessionId) {
      setHistory([]);
      return undefined;
    }
    let cancelled = false;
    getHistoryBySessionId(selectedSessionId).then((response) => {
      if (!cancelled) setHistory(response);
    });
    return () => {
      cancelled = true;
    };
  }, [selectedSessionId]);

  useEffect(() => {
    if (!selectedSessionId) return;

    getGenerativeSession(selectedSessionId).then((session) => {
      setParameters(session.parameters);

      getRelatedComponents(session.task_name).then((relatedComponents) => {
        const relatedModel = relatedComponents.find(
          (component) => component.name === session.model_name,
        );

        if (relatedModel && relatedModel.schema) {
          setSelectedModel(relatedModel);
        }
      });
    });
  }, [selectedSessionId, t, paramsVersion]);

  useEffect(() => {
    if (selectedModel?.schema?.properties) {
      const processedProps = preprocessSchema(selectedModel.schema.properties);
      setValidationSchema(buildYupSchema(processedProps));
    }
  }, [selectedModel]);

  const onParamsUpdate = () => {
    setParamsVersion((prev) => prev + 1);
  };

  const processedProperties = selectedModel?.schema?.properties
    ? preprocessSchema(selectedModel.schema.properties)
    : {};

  const handleUpdateParameters = async (updatedParams) => {
    setParameterErrors([]);
    try {
      const updatedSession = await updateGenerativeSessionParams(
        selectedSessionId,
        updatedParams,
      );
      setParameters(updatedSession.parameters);
      onParamsUpdate(updatedSession.parameters);

      // Advance tour to chat input if tour is running
      const currentTarget =
        tourContext?.steps?.[tourContext?.stepIndex]?.target;
      if (
        tourContext?.run &&
        currentTarget === '[data-tour="parameters-right-panel"]' &&
        !hasAdvancedTourRef.current
      ) {
        hasAdvancedTourRef.current = true;
        const waitForElement = () => {
          const element = document.querySelector('[data-tour="chat-input"]');
          if (element) {
            setTimeout(() => {
              tourContext.nextStep();
            }, 100);
          } else {
            setTimeout(waitForElement, 100);
          }
        };
        setTimeout(waitForElement, 100);
      }
    } catch (error) {
      const errors = getParameterErrors(error);
      if (getParameterErrorMessages(t, errors, processedProperties).length) {
        setParameterErrors(errors);
        return;
      }
      console.error("Failed to update session parameters:", error);
      enqueueSnackbar(t("generative:error.failedToUpdateSession"), {
        variant: "error",
      });
    }
  };

  const formik = useFormik({
    initialValues: parameters,
    validationSchema,
    enableReinitialize: true,
    onSubmit: (values) => handleUpdateParameters(values),
  });

  const theme = useTheme();

  return (
    <SideBar data-tour="parameters-right-panel">
      <Box
        sx={{
          p: 4,
          borderBottom: `1px solid ${theme.palette.ui.border}`,
          flexShrink: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: "flex-start",
          height: 64,
        }}
      >
        <Typography variant="h6" color="text.primary">
          {t("common:modelParameters")}
        </Typography>

        {/* Parameter History Modal */}
        {selectedSessionId && (
          <IconButton
            onClick={() => {
              getHistory();
              setHistoryInfoVisible(true);
            }}
            sx={{
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <HistoryIcon
              sx={{
                color: "primary.main",
              }}
            />
          </IconButton>
        )}
      </Box>

      {selectedSessionId ? (
        <Box sx={{ flex: 1, overflowY: "auto", pt: 4 }}>
          {/* noValidate: the number inputs carry native step/min/max for their
              arrows, and native validation would block saving a value off the
              step grid (0.75 with step 0.1). Formik's schema validates instead. */}
          <form noValidate onSubmit={formik.handleSubmit}>
            <Box sx={{ mr: 4, ml: 4 }}>
              {/* Render the parameter fields */}
              <FormSchemaRenderFields
                component={selectedModel?.name}
                modelSchema={processedProperties}
                formik={formik}
                autoSave={false}
                handleUpdateSchema={(updatedValues) => {
                  formik.setValues((prevValues) => ({
                    ...prevValues,
                    ...updatedValues,
                  }));
                }}
                onFormSubmit={formik.handleSubmit}
                setError={(error) => console.error(error)}
                errorsMessage={formik.errors || {}}
                spacing={2}
              />
              <Box
                sx={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "flex-end",
                  gap: 2,
                  py: 4,
                  position: "sticky",
                  bottom: 0,
                  backgroundColor: "background.box",
                }}
              >
                <ParameterErrorsAlert
                  errors={parameterErrors}
                  properties={processedProperties}
                  onClose={() => setParameterErrors([])}
                  sx={{ alignSelf: "stretch" }}
                />
                <Button
                  type="submit"
                  variant="contained"
                  disabled={!formik.dirty}
                >
                  {t("common:update")}
                </Button>
              </Box>
            </Box>
          </form>
        </Box>
      ) : (
        <Box
          sx={{
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            p: 4,
          }}
        >
          <Typography
            variant="body2"
            sx={{ color: "text.secondary", textAlign: "center" }}
          >
            {t("generative:label.selectSessionToViewParameters")}
          </Typography>
        </Box>
      )}

      {/* Parameter History Modal */}
      <ParameterHistoryModal
        historyChanges={history}
        open={historyInfoVisible}
        taskName={taskName}
        setOpen={setHistoryInfoVisible}
      />
    </SideBar>
  );
}
