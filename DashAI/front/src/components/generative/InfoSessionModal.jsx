import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import Paper from "@mui/material/Paper";
import Chip from "@mui/material/Chip";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableRow from "@mui/material/TableRow";
import { formatDate } from "../../utils";
import { useTranslation } from "react-i18next";
import { useTheme } from "@mui/material/styles";
import InfoModal from "../shared/InfoModal";
import { useGenerative } from "./GenerativeContext";

function formatParameterValue(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "object")
    return value.component ?? JSON.stringify(value);
  return String(value);
}

export default function InfoSessionModal({ sessionData, open, onClose }) {
  const { t } = useTranslation(["generative", "common"]);
  const theme = useTheme();
  const { tasks, workflows } = useGenerative();

  // If no session data is provided, don't render anything
  if (!sessionData) return null;

  const taskDisplayName =
    tasks?.find((task) => task.name === sessionData.task_name)?.display_name ||
    sessionData.task_name;
  const workflowDisplayName =
    workflows?.find((workflow) => workflow.name === sessionData.workflow_name)
      ?.display_name || sessionData.workflow_name;

  const rows = [
    { label: t("common:id"), value: sessionData.id },
    { label: t("common:created"), value: formatDate(sessionData.created) },
    {
      label: t("common:lastModified"),
      value: formatDate(sessionData.last_modified),
    },
  ];

  const extraContent = (
    <>
      <Box sx={{ mb: 6 }}>
        <Chip
          label={taskDisplayName}
          color="primary"
          size="small"
          sx={{ mb: 2 }}
        />
        {sessionData.workflow_name && (
          <Chip
            label={workflowDisplayName}
            variant="outlined"
            size="small"
            sx={{ mb: 2, ml: 1 }}
          />
        )}
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          {t("common:model")}:{" "}
          <span style={{ color: theme.palette.text.primary }}>
            {sessionData.model_name}
          </span>
        </Typography>
      </Box>

      <Typography variant="subtitle2" sx={{ mb: 2 }}>
        {t("common:parameters")}:{" "}
      </Typography>
      <TableContainer
        component={Paper}
        sx={{ mb: 6, bgcolor: "rgba(0,0,0,0.2)" }}
      >
        <Table size="small">
          <TableBody>
            {Object.entries(sessionData.parameters || {}).map(
              ([key, value]) => (
                <TableRow key={key}>
                  <TableCell
                    component="th"
                    scope="row"
                    sx={{ color: "text.secondary" }}
                  >
                    {key.replace(/_/g, " ")}
                  </TableCell>
                  <TableCell align="right">
                    {formatParameterValue(value)}
                  </TableCell>
                </TableRow>
              ),
            )}
          </TableBody>
        </Table>
      </TableContainer>
    </>
  );

  return (
    <InfoModal
      title={t("generative:label.sessionInformation")}
      subtitle={sessionData.name}
      rows={rows}
      extraContent={extraContent}
      open={open}
      onClose={onClose}
    />
  );
}
