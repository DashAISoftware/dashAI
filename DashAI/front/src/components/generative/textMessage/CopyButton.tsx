import { useEffect, useRef, useState } from "react";
import { IconButton, Tooltip } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import CheckRoundedIcon from "@mui/icons-material/CheckRounded";
import ContentCopyRoundedIcon from "@mui/icons-material/ContentCopyRounded";
import { useTranslation } from "react-i18next";

const COPIED_MS = 2000;

interface CopyButtonProps {
  text: string;
  label?: string;
}

export function CopyButton({ text, label }: CopyButtonProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const [copied, setCopied] = useState(false);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(
    () => () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    },
    [],
  );

  const handleCopy = () => {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      if (timerRef.current) clearTimeout(timerRef.current);
      timerRef.current = setTimeout(() => setCopied(false), COPIED_MS);
    });
  };

  const title = copied ? t("common:copied") : (label ?? t("common:copy"));

  return (
    <Tooltip title={title}>
      <IconButton
        aria-label={label ?? t("common:copy")}
        onClick={handleCopy}
        sx={{
          width: 26,
          height: 26,
          p: 0,
          borderRadius: `${theme.layout.radius.control - 2}px`,
          color: copied ? "primary.main" : "text.secondary",
          "& svg": { fontSize: 15 },
          "&:hover": {
            bgcolor: alpha(theme.palette.primary.main, 0.06),
            color: "primary.main",
          },
        }}
      >
        {copied ? <CheckRoundedIcon /> : <ContentCopyRoundedIcon />}
      </IconButton>
    </Tooltip>
  );
}
