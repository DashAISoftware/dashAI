import { useTheme } from "@mui/material/styles";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import { useTranslation } from "react-i18next";
import UploadConfirmDialog from "./UploadConfirmDialog";

interface CloseUploadConfirmDialogProps {
  open: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}

export default function CloseUploadConfirmDialog({
  open,
  onCancel,
  onConfirm,
}: CloseUploadConfirmDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative"]);
  return (
    <UploadConfirmDialog
      open={open}
      title={t("generative:documentUpload.closeConfirmTitle")}
      body={t("generative:documentUpload.closeConfirmBody")}
      confirmLabel={t("generative:documentUpload.closeConfirmAction")}
      tone={theme.palette.warning.main}
      Icon={WarningAmberRoundedIcon}
      onCancel={onCancel}
      onConfirm={onConfirm}
    />
  );
}
