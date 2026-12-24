import { IconButton, Tooltip, Typography } from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import CloseIcon from "@mui/icons-material/Close";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import Callout from "../shared/Callout";
import {
  getParameterErrorMessages as getParameterErrorMessagesJs,
  getParameterErrors as getParameterErrorsJs,
} from "./parameterErrors";

export type ParameterError = Record<string, unknown>;

export const getParameterErrors = getParameterErrorsJs as unknown as (
  error: unknown,
) => ParameterError[];

export const getParameterErrorMessages =
  getParameterErrorMessagesJs as unknown as (
    t: TFunction,
    errors: ParameterError[],
    properties: Record<string, unknown>,
  ) => string[];

interface ParameterErrorsAlertProps {
  title: string;
  errors: ParameterError[];
  properties: Record<string, unknown>;
  onClose: () => void;
  sx?: SxProps<Theme>;
}

export default function ParameterErrorsAlert({
  title,
  errors,
  properties,
  onClose,
  sx,
}: ParameterErrorsAlertProps) {
  const theme = useTheme();
  const { t } = useTranslation(["configurableObject", "common"]);
  const messages = getParameterErrorMessages(t, errors, properties);

  if (!messages.length) return null;

  return (
    <Callout
      tone={theme.palette.error.main}
      Icon={ErrorOutlineRoundedIcon}
      title={title}
      sx={sx}
      action={
        <Tooltip title={t("common:close")}>
          <IconButton
            size="small"
            aria-label={t("common:close")}
            onClick={onClose}
            sx={{ color: "text.secondary" }}
          >
            <CloseIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      }
    >
      {messages.map((message) => (
        <Typography
          key={message}
          variant="subtitle2"
          sx={{ mt: 0.5, color: "text.secondary", overflowWrap: "anywhere" }}
        >
          {message}
        </Typography>
      ))}
    </Callout>
  );
}
