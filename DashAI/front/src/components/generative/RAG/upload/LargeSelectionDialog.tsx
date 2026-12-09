import { useTheme } from "@mui/material/styles";
import LibraryAddCheckOutlinedIcon from "@mui/icons-material/LibraryAddCheckOutlined";
import { useTranslation } from "react-i18next";
import UploadConfirmDialog from "./UploadConfirmDialog";

interface LargeSelectionDialogProps {
  open: boolean;
  count: number;
  onCancel: () => void;
  onConfirm: () => void;
}

export default function LargeSelectionDialog({
  open,
  count,
  onCancel,
  onConfirm,
}: LargeSelectionDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative"]);
  return (
    <UploadConfirmDialog
      open={open}
      title={t("generative:documentUpload.largeSelectionTitle")}
      body={t("generative:documentUpload.largeSelectionBody", { count })}
      confirmLabel={t("generative:documentUpload.largeSelectionConfirm")}
      tone={theme.palette.primary.main}
      Icon={LibraryAddCheckOutlinedIcon}
      onCancel={onCancel}
      onConfirm={onConfirm}
    />
  );
}
