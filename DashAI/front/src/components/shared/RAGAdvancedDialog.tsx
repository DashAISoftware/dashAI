import { useId, type ReactNode } from "react";
import {
  Box,
  Dialog,
  IconButton,
  Tooltip,
  Typography,
  type DialogProps,
} from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import CloseIcon from "@mui/icons-material/Close";
import { useTranslation } from "react-i18next";
import { dialogSurfaceSx as dialogSurfaceSxJs } from "../../styles/surfaces";

const dialogSurfaceSx = dialogSurfaceSxJs as unknown as (
  theme: Theme,
) => SxProps<Theme>;

type SxObject = Record<string, unknown>;

interface RAGAdvancedDialogProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: ReactNode;
  children?: ReactNode;
  actions?: ReactNode;
  maxWidth?: DialogProps["maxWidth"];
  minHeight?: number | string;
  contentSx?: SxObject;
  paperSx?: SxObject;
  dialogProps?: Partial<DialogProps>;
  closeDisabled?: boolean;
}

export default function RAGAdvancedDialog({
  open,
  onClose,
  title,
  subtitle,
  children,
  actions,
  maxWidth = "md",
  minHeight = 500,
  contentSx,
  paperSx,
  dialogProps,
  closeDisabled = false,
}: RAGAdvancedDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const titleId = useId();

  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth={maxWidth}
      fullWidth
      aria-labelledby={titleId}
      {...dialogProps}
      slotProps={{
        ...dialogProps?.slotProps,
        paper: {
          sx: [
            dialogSurfaceSx(theme),
            {
              display: "flex",
              flexDirection: "column",
              minHeight: { xs: 0, sm: minHeight },
              maxHeight: "calc(100% - 48px)",
            },
            paperSx ?? {},
          ] as SxProps<Theme>,
        },
      }}
    >
      <Box
        sx={{
          flexShrink: 0,
          display: "flex",
          alignItems: subtitle ? "flex-start" : "center",
          gap: 3,
          px: 5,
          pt: 5,
          pb: 3.5,
          borderBottom: `1px solid ${theme.palette.divider}`,
        }}
      >
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography
            id={titleId}
            component="h2"
            sx={{
              fontSize: 17,
              fontWeight: 700,
              lineHeight: 1.35,
              overflowWrap: "anywhere",
            }}
          >
            {title}
          </Typography>
          {subtitle && (
            <Typography
              component="div"
              sx={{ mt: 0.5, fontSize: 13, color: "text.secondary" }}
            >
              {subtitle}
            </Typography>
          )}
        </Box>
        <Tooltip title={t("common:close")}>
          <span>
            <IconButton
              size="small"
              aria-label={t("common:close")}
              onClick={onClose}
              disabled={closeDisabled}
              sx={{ color: "text.secondary", mr: -1 }}
            >
              <CloseIcon fontSize="small" />
            </IconButton>
          </span>
        </Tooltip>
      </Box>

      <Box
        sx={
          [
            {
              flex: 1,
              minHeight: 0,
              overflowY: "auto",
              overscrollBehavior: "contain",
              px: 5,
              py: 4,
            },
            contentSx ?? {},
          ] as SxProps<Theme>
        }
      >
        {children}
      </Box>

      {actions && (
        <Box
          sx={{
            flexShrink: 0,
            display: "flex",
            justifyContent: "flex-end",
            alignItems: "center",
            flexWrap: "wrap",
            gap: 2,
            px: 5,
            py: 3.5,
            borderTop: `1px solid ${theme.palette.divider}`,
          }}
        >
          {actions}
        </Box>
      )}
    </Dialog>
  );
}
