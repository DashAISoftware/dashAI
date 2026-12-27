import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import LoadingText from "../shared/LoadingText";
import StatusMark from "../shared/logo/StatusMark";
import type { DatafileStatus } from "../../api/hub";
import {
  downloadMarkState,
  downloadStatusLabel,
  downloadStatusTone,
} from "./hubUtils";

interface HubDownloadStatusProps {
  status: DatafileStatus;
}

export default function HubDownloadStatus({ status }: HubDownloadStatusProps) {
  const theme = useTheme();
  const { t } = useTranslation(["hub"]);
  const label = downloadStatusLabel(t, status);
  return (
    <Box
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 1.5,
        minWidth: 0,
        maxWidth: "100%",
      }}
    >
      <StatusMark
        color={downloadStatusTone(theme, status)}
        state={downloadMarkState(status)}
      />
      <Typography
        variant="subtitle2"
        component="span"
        noWrap
        sx={{ color: "text.secondary", minWidth: 0 }}
      >
        {status === "downloading" ? <LoadingText>{label}</LoadingText> : label}
      </Typography>
    </Box>
  );
}
