import { Alert, Box } from "@mui/material";
import { useTranslation } from "react-i18next";
import { getParameterErrorMessages } from "./parameterErrors";

export default function ParameterErrorsAlert({
  errors,
  properties,
  onClose,
  sx,
}) {
  const { t } = useTranslation(["generative", "common"]);
  const messages = getParameterErrorMessages(t, errors, properties);

  if (!messages.length) return null;

  return (
    <Alert
      severity="error"
      onClose={onClose}
      closeText={t("common:close")}
      sx={sx}
    >
      {messages.map((message) => (
        <Box key={message}>{message}</Box>
      ))}
    </Alert>
  );
}
