import { Tooltip } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import { useTranslation } from "react-i18next";
import RowActionButton from "../shared/RowActionButton";
import { SpecStatus } from "../shared/SpecSheet";
import type { Datafile } from "../../api/hub";

interface HubRowActionProps {
  name: string;
  download: Datafile | null;
  starting: boolean;
  onDownload: () => void;
  onShow: () => void;
}

export default function HubRowAction({
  name,
  download,
  starting,
  onDownload,
  onShow,
}: HubRowActionProps) {
  const theme = useTheme();
  const { t } = useTranslation(["hub"]);
  const status = download?.status ?? null;

  if (starting || status === "downloading") {
    return (
      <RowActionButton busy onClick={onShow}>
        {t("hub:downloading")}
      </RowActionButton>
    );
  }

  if (status === "ready") {
    return (
      <SpecStatus
        label={t("hub:downloaded")}
        tone={theme.palette.success.main}
      />
    );
  }

  if (status === "error") {
    return (
      <Tooltip title={t("hub:downloadFailed")} placement="top">
        <span>
          <RowActionButton
            onClick={onDownload}
            ariaLabel={`${t("hub:downloadFailed")}. ${t("hub:retry")}: ${name}`}
            icon={
              <ErrorOutlineRoundedIcon
                sx={{ fontSize: "15px !important", color: "error.main" }}
              />
            }
          >
            {t("hub:retry")}
          </RowActionButton>
        </span>
      </Tooltip>
    );
  }

  return (
    <RowActionButton
      onClick={onDownload}
      ariaLabel={`${t("hub:download")}: ${name}`}
    >
      {t("hub:download")}
    </RowActionButton>
  );
}
