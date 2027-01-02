import type { ComponentType, ReactNode } from "react";
import { Box, Dialog, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import DialogHeaderView from "../shared/DialogHeader";
import SpecSheet, { type SpecCellData } from "../shared/SpecSheet";
import { InfoHeading, ParamGrid } from "../models/session/InfoSheet";
import { dialogSurfaceSx } from "../../styles/surfaces";
import type { ParamSchemas } from "../../utils/paramDisplay";
import { formatDate as formatDateJs } from "../../pages/results/constants/formatDate";
import { useTaskDisplayName as useTaskDisplayNameJs } from "../../hooks/generative/useTaskDisplayName";
import workflowIcon from "./workflowIcon";
import {
  formatParamValue,
  propertyLabel,
  useGenerativeSlice,
  type GenerativeSession,
} from "./generativeTypes";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  title: ReactNode;
  subtitle?: ReactNode;
  onClose?: () => void;
}>;
const formatDate = formatDateJs as unknown as (value: unknown) => string;
const useTaskDisplayName = useTaskDisplayNameJs as unknown as (
  name?: string | null,
) => string;

interface InfoSessionModalProps {
  sessionData: GenerativeSession | null;
  open: boolean;
  onClose: () => void;
}

export default function InfoSessionModal({
  sessionData,
  open,
  onClose,
}: InfoSessionModalProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative", "common", "configurableObject"]);
  const { models, modelLabel } = useGenerativeSlice();
  const taskLabel = useTaskDisplayName(sessionData?.task_name);
  const workflowLabel = useTaskDisplayName(sessionData?.workflow_name);

  if (!sessionData) return null;

  const properties =
    models.find((model) => model.name === sessionData.model_name)?.schema
      ?.properties ?? {};
  const cells: SpecCellData[] = [
    { key: "task", label: t("common:task"), value: taskLabel },
    {
      key: "workflow",
      label: t("generative:info.workflow"),
      value: workflowLabel,
    },
    {
      key: "model",
      label: t("common:model"),
      value: sessionData.model_name ? modelLabel(sessionData.model_name) : "",
    },
    {
      key: "created",
      label: t("common:created"),
      value: sessionData.created ? formatDate(sessionData.created) : "",
    },
    {
      key: "modified",
      label: t("common:lastModified"),
      value: sessionData.last_modified
        ? formatDate(sessionData.last_modified)
        : "",
    },
    {
      key: "description",
      label: t("common:description"),
      value: sessionData.description?.trim() ?? "",
      wide: true,
    },
  ];
  const parameters = sessionData.parameters ?? {};

  return (
    <Dialog
      open={open}
      onClose={onClose}
      fullWidth
      maxWidth="sm"
      onClick={(event) => event.stopPropagation()}
      slotProps={{ paper: { sx: [dialogSurfaceSx, { maxWidth: 680 }] } }}
    >
      <DialogHeader
        title={t("generative:label.sessionInformation")}
        subtitle={sessionData.name}
        onClose={onClose}
      />
      <Box
        sx={{
          px: 6,
          pt: 2,
          pb: 6,
          overflowY: "auto",
          flex: 1,
          minHeight: 0,
          display: "flex",
          flexDirection: "column",
          gap: 5,
        }}
      >
        <SpecSheet
          title={sessionData.name}
          Icon={workflowIcon(sessionData.workflow_name)}
          iconColor={theme.palette.accent.teal}
          status={
            <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
              {taskLabel}
            </Typography>
          }
          cells={cells.filter((cell) => cell.key !== "task")}
        />
        {Object.keys(parameters).length > 0 && (
          <Box component="section">
            <InfoHeading>{t("common:parameters")}</InfoHeading>
            <ParamGrid
              params={parameters}
              properties={properties as ParamSchemas}
              label={(key) => propertyLabel(key, properties[key])}
              shown={(key, value) =>
                formatParamValue(value, t, properties[key])
              }
            />
          </Box>
        )}
      </Box>
    </Dialog>
  );
}
