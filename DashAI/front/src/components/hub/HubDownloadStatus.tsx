import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import LoadingText from "../shared/LoadingText";
import type { DatafileStatus } from "../../api/hub";
import { downloadStatusLabel, downloadStatusTone } from "./hubUtils";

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
      <Box
        aria-hidden
        sx={{
          width: 7,
          height: 7,
          flexShrink: 0,
          borderRadius: "50%",
          bgcolor: downloadStatusTone(theme, status),
        }}
      />
      <Typography
        component="span"
        noWrap
        sx={{ fontSize: 12.5, color: "text.secondary", minWidth: 0 }}
      >
        {status === "downloading" ? <LoadingText>{label}</LoadingText> : label}
      </Typography>
    </Box>
  );
}
