import type { ReactNode } from "react";
import { Box, IconButton, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import OpenInFullIcon from "@mui/icons-material/OpenInFull";
import DeleteRoundedIcon from "@mui/icons-material/DeleteRounded";
import { useTranslation } from "react-i18next";
import { getRunStatus as getRunStatusJs } from "../../../utils/runStatus";

const getRunStatus = getRunStatusJs as unknown as (
  status: number,
  t: (key: string) => string,
) => string;

interface OperationCardProps {
  id?: string;
  title: string;
  status: number;
  highlighted?: boolean;
  canExpand?: boolean;
  onExpand?: () => void;
  onDelete: () => void;
  deleteDisabled?: boolean;
  deleteLabel?: string;
  children: ReactNode;
}

export default function OperationCard({
  id,
  title,
  status,
  highlighted = false,
  canExpand = false,
  onExpand,
  onDelete,
  deleteDisabled = false,
  deleteLabel,
  children,
}: OperationCardProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const running = status === 1 || status === 2;
  const tone =
    status === 3
      ? theme.palette.success.main
      : status === 4
        ? theme.palette.error.main
        : status === 5
          ? theme.palette.cancelled.main
          : running
            ? theme.palette.info.main
            : theme.palette.text.disabled;
  const iconSx = {
    borderRadius: `${theme.layout.radius.control}px`,
  };

  return (
    <Box
      id={id}
      component="article"
      aria-label={title}
      sx={{
        position: "relative",
        bgcolor: "background.paper",
        border: `1px solid ${theme.palette.ui.border}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        zIndex: highlighted ? 1 : 0,
        "&::before": {
          content: '""',
          position: "absolute",
          top: 0,
          left: 16,
          width: 28,
          height: 3,
          backgroundColor: tone,
          transform: `skewY(${theme.layout.dash.slope})`,
          transformOrigin: "left top",
        },
        "@keyframes newItemHighlight": {
          "0%": { boxShadow: "none" },
          "20%": {
            boxShadow: `0 0 0 3px ${alpha(
              theme.palette.primary.main,
              0.65,
            )}, 0 0 24px 8px ${alpha(theme.palette.primary.main, 0.2)}`,
          },
          "100%": { boxShadow: "none" },
        },
        animation: highlighted
          ? "newItemHighlight 4s ease-in-out forwards"
          : "none",
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 2,
          pl: 4,
          pr: 2,
          py: 2.5,
          borderBottom: `1px solid ${theme.palette.divider}`,
        }}
      >
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography
            component="h3"
            sx={{
              fontSize: 14,
              fontWeight: 650,
              lineHeight: 1.3,
              overflowWrap: "anywhere",
            }}
          >
            {title}
          </Typography>
          <Box
            sx={{ display: "flex", alignItems: "center", gap: 1.25, mt: 0.5 }}
          >
            <Box
              component="span"
              aria-hidden
              sx={{ width: 7, height: 7, borderRadius: "50%", bgcolor: tone }}
            />
            <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
              {getRunStatus(status, t)}
            </Typography>
          </Box>
        </Box>
        {canExpand && onExpand && (
          <Tooltip title={t("common:openFullWidth")}>
            <IconButton
              size="small"
              aria-label={t("common:openFullWidth")}
              onClick={onExpand}
              sx={{
                ...iconSx,
                color: "text.secondary",
                "&:hover": { color: "primary.main" },
              }}
            >
              <OpenInFullIcon sx={{ fontSize: 17 }} />
            </IconButton>
          </Tooltip>
        )}
        <Tooltip title={deleteLabel ?? t("common:delete")}>
          <span>
            <IconButton
              size="small"
              aria-label={deleteLabel ?? t("common:delete")}
              onClick={onDelete}
              disabled={deleteDisabled}
              sx={{ ...iconSx, color: "error.main" }}
            >
              <DeleteRoundedIcon sx={{ fontSize: 18 }} />
            </IconButton>
          </span>
        </Tooltip>
      </Box>
      <Box sx={{ p: 3 }}>{children}</Box>
    </Box>
  );
}
