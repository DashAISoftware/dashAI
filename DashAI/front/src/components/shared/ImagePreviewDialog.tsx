import { useId, type ComponentType, type ReactNode } from "react";
import { Box, Dialog, DialogActions, DialogContent } from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import ImageOutlinedIcon from "@mui/icons-material/ImageOutlined";
import { useTranslation } from "react-i18next";
import DashButton from "./DashButton";
import DialogHeaderView from "./DialogHeader";
import {
  dialogSurfaceSx as dialogSurfaceSxJs,
  iconTileSx as iconTileSxJs,
} from "../../styles/surfaces";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: ReactNode;
  subtitle?: ReactNode;
  icon?: ReactNode;
  onClose?: () => void;
}>;

const dialogSurfaceSx = dialogSurfaceSxJs as unknown as (
  theme: Theme,
) => Record<string, unknown>;

const iconTileSx = iconTileSxJs as unknown as (
  theme: Theme,
  color: string,
  size: number,
) => SxProps<Theme>;

interface ImagePreviewDialogProps {
  open: boolean;
  onClose: () => void;
  src: string;
  alt: string;
  title: ReactNode;
  subtitle?: string | null;
  secondaryAction?: ReactNode;
  iconColor?: string;
}

export default function ImagePreviewDialog({
  open,
  onClose,
  src,
  alt,
  title,
  subtitle = null,
  secondaryAction = null,
  iconColor,
}: ImagePreviewDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const titleId = useId();
  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth={false}
      aria-labelledby={titleId}
      slotProps={{
        paper: {
          sx: {
            ...dialogSurfaceSx(theme),
            m: 3,
            width: "auto",
            minWidth: { sm: 480 },
            maxWidth: "calc(100vw - 48px)",
            maxHeight: "calc(100vh - 48px)",
          },
        },
      }}
    >
      <DialogHeader
        id={titleId}
        title={title}
        subtitle={subtitle ?? undefined}
        icon={
          <Box
            sx={iconTileSx(theme, iconColor ?? theme.palette.accent.brown, 36)}
          >
            <ImageOutlinedIcon sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onClose}
      />
      <DialogContent
        sx={{
          px: 6,
          pb: 5,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <Box
          component="img"
          src={src}
          alt={alt}
          sx={{
            display: "block",
            maxWidth: "100%",
            maxHeight: "calc(100vh - 260px)",
            objectFit: "contain",
            borderRadius: `${theme.layout.radius.control}px`,
          }}
        />
      </DialogContent>
      <DialogActions
        sx={{
          px: 6,
          py: 3.5,
          gap: 2,
          backgroundColor: theme.palette.background.box,
          borderTop: `1px solid ${theme.palette.ui.border}`,
        }}
      >
        {secondaryAction}
        <DashButton onClick={onClose}>{t("common:close")}</DashButton>
      </DialogActions>
    </Dialog>
  );
}
