import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type ComponentType,
  type Dispatch,
  type SetStateAction,
} from "react";
import { Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import useSchemaJs from "../../hooks/useSchema";
import ConfigureReportStepView from "./ConfigureReportStep";
import { createAndRunReport as createAndRunReportJs } from "./createAndRunReport";
import Callout from "../shared/Callout";
import ModelFormDialog from "../models/session/ModelFormDialog";
import type { SessionModel } from "../models/session/runTypes";

interface ReportDraft {
  run_id: number;
  report_name: string;
  parameters: Record<string, unknown> | null;
}

const useSchema = useSchemaJs as unknown as (options: {
  modelName: string | null;
}) => { defaultValues: Record<string, unknown> | null; loading: boolean };

const ConfigureReportStep =
  ConfigureReportStepView as unknown as ComponentType<{
    newReport: ReportDraft;
    setNewReport: Dispatch<SetStateAction<ReportDraft>>;
    setNextEnabled: (enabled: boolean) => void;
    formSubmitRef: { current: unknown };
    defaultValues: Record<string, unknown> | null;
  }>;

const createAndRunReport = createAndRunReportJs as unknown as (options: {
  runId: number;
  reportName: string;
  parameters: Record<string, unknown>;
  t: unknown;
  enqueueSnackbar: unknown;
  onCreated?: () => void;
}) => Promise<unknown>;

interface InlineReportCreatorProps {
  open: boolean;
  runId: number;
  runName?: string | null;
  reportName: string;
  displayName?: string | null;
  component?: SessionModel | null;
  onCreated?: () => void;
  onCancel: () => void;
}

export default function InlineReportCreator({
  open,
  runId,
  runName,
  reportName,
  displayName,
  component,
  onCreated,
  onCancel,
}: InlineReportCreatorProps) {
  const theme = useTheme();
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["reports", "common"]);
  const formSubmitRef = useRef(null);

  const { defaultValues, loading: schemaLoading } = useSchema({
    modelName: reportName,
  });
  const hasParameters =
    Boolean(defaultValues) && Object.keys(defaultValues ?? {}).length > 0;

  const defaultNewReport = useMemo<ReportDraft>(
    () => ({ run_id: runId, report_name: reportName, parameters: null }),
    [runId, reportName],
  );

  const [newReport, setNewReport] = useState<ReportDraft>(defaultNewReport);
  const [valid, setValid] = useState(true);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (!open) {
      setNewReport(defaultNewReport);
      setValid(true);
    }
  }, [open, defaultNewReport]);

  const handleCreate = async () => {
    setIsLoading(true);
    try {
      await createAndRunReport({
        runId: newReport.run_id,
        reportName: newReport.report_name,
        parameters: newReport.parameters ?? {},
        t,
        enqueueSnackbar,
        onCreated,
      });
      onCancel();
    } catch (error) {
      enqueueSnackbar(t("reports:error.create"), { variant: "error" });
      console.error("Error details:", error);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <ModelFormDialog
      open={open}
      onClose={onCancel}
      busy={isLoading}
      minHeight={0}
      title={displayName || reportName}
      subtitle={t("reports:label.newReport")}
      context={runName}
      model={component}
      primaryLabel={t("reports:button.create")}
      onPrimary={handleCreate}
      primaryDisabled={!valid || schemaLoading}
    >
      {hasParameters ? (
        <ConfigureReportStep
          newReport={newReport}
          setNewReport={setNewReport}
          setNextEnabled={setValid}
          formSubmitRef={formSubmitRef}
          defaultValues={defaultValues}
        />
      ) : (
        <Callout
          tone={theme.palette.info.main}
          Icon={InfoOutlinedIcon}
          title={
            <Typography
              variant="subtitle2"
              component="span"
              sx={{ fontWeight: 500, lineHeight: 1.5 }}
            >
              {t("reports:message.coversEveryPartition")}
            </Typography>
          }
        />
      )}
    </ModelFormDialog>
  );
}
