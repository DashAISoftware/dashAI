import { Box } from "@mui/material";
import { useTranslation } from "react-i18next";
import LoadingText from "../shared/LoadingText";

export default function RouteFallback() {
  const { t } = useTranslation(["common"]);
  return (
    <Box
      sx={{
        height: "100%",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        p: 6,
      }}
    >
      <LoadingText live sx={{ fontSize: 14, color: "text.secondary" }}>
        {t("common:loading")}
      </LoadingText>
    </Box>
  );
}
