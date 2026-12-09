import { useId, type ComponentType, type ReactNode } from "react";
import { Box, Dialog, DialogActions, DialogContent } from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import ArticleOutlinedIcon from "@mui/icons-material/ArticleOutlined";
import { useTranslation } from "react-i18next";
import DashButton from "../shared/DashButton";
import DialogHeaderView from "../shared/DialogHeader";
import {
  dialogSurfaceSx as dialogSurfaceSxJs,
  iconTileSx as iconTileSxJs,
} from "../../styles/surfaces";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: ReactNode;
  icon?: ReactNode;
  onClose?: () => void;
}>;

const dialogSurfaceSx = dialogSurfaceSxJs as unknown as (
  theme: Theme,
) => SxProps<Theme>;

const iconTileSx = iconTileSxJs as unknown as (
  theme: Theme,
  color: string,
  size: number,
) => SxProps<Theme>;

interface FilePreviewDialogProps {
  open: boolean;
  onClose: () => void;
  title: string;
  src: string | null;
}

export default function FilePreviewDialog({
  open,
  onClose,
  title,
  src,
}: FilePreviewDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const titleId = useId();
  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth="lg"
      fullWidth
      aria-labelledby={titleId}
      slotProps={{ paper: { sx: dialogSurfaceSx(theme) } }}
    >
      <DialogHeader
        id={titleId}
        title={title}
        icon={
          <Box sx={iconTileSx(theme, theme.palette.accent.amber, 36)}>
            <ArticleOutlinedIcon sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onClose}
      />
      <DialogContent sx={{ px: 6, pb: 5 }}>
        <Box
          sx={{
            height: "70vh",
            overflow: "hidden",
            borderRadius: `${theme.layout.radius.surface}px`,
            border: `1px solid ${theme.palette.ui.borderMed}`,
          }}
        >
          {src && (
            <Box
              component="iframe"
              title={title}
              src={src}
              sx={{
                display: "block",
                width: "100%",
                height: "100%",
                border: 0,
              }}
            />
          )}
        </Box>
      </DialogContent>
      <DialogActions
        sx={{
          px: 6,
          py: 3.5,
          backgroundColor: theme.palette.background.box,
          borderTop: `1px solid ${theme.palette.ui.border}`,
        }}
      >
        <DashButton onClick={onClose}>{t("common:close")}</DashButton>
      </DialogActions>
    </Dialog>
  );
}
