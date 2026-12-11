import { Alert, Box } from "@mui/material";
import { useTranslation } from "react-i18next";

export default function ParameterErrorsAlert({ messages, onClose, sx }) {
  const { t } = useTranslation(["common"]);

  if (!messages?.length) return null;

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
