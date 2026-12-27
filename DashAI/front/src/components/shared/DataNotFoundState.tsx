import { Box } from "@mui/material";
import ArrowBackRoundedIcon from "@mui/icons-material/ArrowBackRounded";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import OperationState from "../models/runResults/OperationState";
import DashButton from "./DashButton";

interface DataNotFoundStateProps {
  message: string;
  backTo?: string;
  backLabel?: string;
}

export default function DataNotFoundState({
  message,
  backTo = "/app/data",
  backLabel,
}: DataNotFoundStateProps) {
  const { t } = useTranslation(["common"]);
  const navigate = useNavigate();
  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        gap: 3,
        maxWidth: 640,
        mx: "auto",
        pt: 6,
      }}
    >
      <OperationState kind="failed" minHeight={220}>
        {message}
      </OperationState>
      <Box sx={{ display: "flex", justifyContent: "center" }}>
        <DashButton
          tone="secondary"
          startIcon={<ArrowBackRoundedIcon />}
          onClick={() => navigate(backTo)}
        >
          {backLabel ?? t("common:backToData")}
        </DashButton>
      </Box>
    </Box>
  );
}
