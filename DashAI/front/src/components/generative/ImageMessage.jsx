import { useTheme } from "@mui/material";
import { useTranslation } from "react-i18next";
import api from "../../api/api";
import ZoomableImage from "../shared/ZoomableImage";

export function ImageMessage({ image }) {
  const { t } = useTranslation(["common"]);
  const theme = useTheme();

  return (
    <ZoomableImage
      src={`${api.defaults.baseURL}/v1/generative-process/file/${image}`}
      alt={t("common:image")}
      iconColor={theme.palette.accent.teal}
      imgSx={{ maxHeight: 300, objectFit: "contain", borderRadius: 1 }}
    />
  );
}
