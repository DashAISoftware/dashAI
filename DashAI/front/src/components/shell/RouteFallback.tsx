import { Box } from "@mui/material";
import { useTranslation } from "react-i18next";
import LoadingText from "../shared/LoadingText";
import LoadingMark from "../shared/logo/LoadingMark";

export default function RouteFallback() {
  const { t } = useTranslation(["common"]);
  return (
    <Box
      sx={{
        height: "100%",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        flexDirection: "column",
        gap: 2,
        p: 6,
      }}
    >
      <LoadingMark />
      <LoadingText
        live
        sx={{ fontSize: "subtitle1.fontSize", color: "text.secondary" }}
      >
        {t("common:loading")}
      </LoadingText>
    </Box>
  );
}
