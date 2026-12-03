import {
  useEffect,
  useId,
  useState,
  type ComponentType,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { Box, Dialog, IconButton, Tooltip, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import { useTranslation } from "react-i18next";
import DialogHeaderView from "./DialogHeader";
import { dialogSurfaceSx } from "../../styles/surfaces";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: ReactNode;
  subtitle?: ReactNode;
  onClose?: () => void;
  children?: ReactNode;
}>;

const MIN_CHART_HEIGHT = 240;
const VIEWPORT_GAP = 24;

export interface ChartExpandPosition {
  index: number;
  total: number;
  onStep: (delta: number) => void;
}

interface ChartExpandDialogProps {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  interactive?: boolean;
  position?: ChartExpandPosition | null;
  children: (height: number) => ReactNode;
}

export default function ChartExpandDialog({
  open,
  onClose,
  title,
  interactive = true,
  position = null,
  children,
}: ChartExpandDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const titleId = useId();
  const [body, setBody] = useState<HTMLDivElement | null>(null);
  const [height, setHeight] = useState<number | null>(null);
  const canStep = Boolean(position && position.total > 1);

  useEffect(() => {
    if (!body || typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(([entry]) => {
      setHeight(
        Math.max(MIN_CHART_HEIGHT, Math.floor(entry.contentRect.height)),
      );
    });
    observer.observe(body);
    return () => observer.disconnect();
  }, [body]);

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (!canStep || !position) return;
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      position.onStep(-1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      position.onStep(1);
    }
  };

  const stepButtonSx = {
    width: 30,
    height: 30,
    borderRadius: `${theme.layout.radius.control}px`,
    border: `1px solid ${theme.palette.ui.border}`,
    color: "text.secondary",
    "&:hover": {
      color: "text.primary",
      borderColor: theme.palette.ui.borderMed,
    },
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth={false}
      aria-labelledby={titleId}
      onKeyDown={handleKeyDown}
      slotProps={{
        paper: {
          sx: [
            dialogSurfaceSx(theme),
            {
              m: 0,
              width: `calc(100vw - ${VIEWPORT_GAP * 2}px)`,
              height: `calc(100vh - ${VIEWPORT_GAP * 2}px)`,
              maxWidth: "none",
              maxHeight: "none",
              display: "flex",
              flexDirection: "column",
              outline: "none",
            },
          ],
        },
      }}
    >
      <DialogHeader
        id={titleId}
        title={title}
        subtitle={interactive ? t("common:chartZoomHint") : undefined}
        onClose={onClose}
      >
        {canStep && position && (
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 1.5,
              flexShrink: 0,
              alignSelf: "center",
            }}
          >
            <Tooltip title={t("common:previousChart")}>
              <IconButton
                size="small"
                aria-label={t("common:previousChart")}
                onClick={() => position.onStep(-1)}
                sx={stepButtonSx}
              >
                <ChevronLeftIcon fontSize="small" />
              </IconButton>
            </Tooltip>
            <Typography
              sx={{
                fontFamily: '"Geist Mono", monospace',
                fontSize: 12,
                color: "text.secondary",
                minWidth: 56,
                textAlign: "center",
              }}
            >
              {t("common:chartPosition", {
                current: position.index + 1,
                total: position.total,
              })}
            </Typography>
            <Tooltip title={t("common:nextChart")}>
              <IconButton
                size="small"
                aria-label={t("common:nextChart")}
                onClick={() => position.onStep(1)}
                sx={stepButtonSx}
              >
                <ChevronRightIcon fontSize="small" />
              </IconButton>
            </Tooltip>
          </Box>
        )}
      </DialogHeader>
      <Box
        ref={setBody}
        sx={{
          flex: 1,
          minHeight: 0,
          overflow: "auto",
          px: 6,
          py: 4,
          borderTop: `1px solid ${theme.palette.ui.border}`,
        }}
      >
        {height != null && children(height)}
      </Box>
    </Dialog>
  );
}
