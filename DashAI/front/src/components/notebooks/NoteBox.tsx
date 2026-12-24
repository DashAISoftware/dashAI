import type { HTMLAttributes, ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useTranslation } from "react-i18next";

interface NoteBoxProps extends HTMLAttributes<HTMLDivElement> {
  message: ReactNode;
  className?: string;
}

export default function NoteBox({
  message,
  className = "",
  ...props
}: NoteBoxProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  return (
    <Box
      className={className}
      {...props}
      sx={{
        display: "flex",
        alignItems: "flex-start",
        gap: 2.5,
        px: 3.5,
        py: 3,
        borderRadius: `${theme.layout.radius.surface}px`,
        bgcolor: alpha(
          theme.palette.primary.main,
          theme.palette.mode === "dark" ? 0.1 : 0.05,
        ),
        border: `1px solid ${alpha(theme.palette.primary.main, 0.22)}`,
      }}
    >
      <InfoOutlinedIcon
        sx={{ fontSize: 18, color: "primary.main", mt: 0.25 }}
      />
      <Box sx={{ minWidth: 0 }}>
        <Typography
          variant="subtitle2"
          sx={{ fontWeight: 600, color: "primary.main" }}
        >
          {t("common:note")}
        </Typography>
        <Typography variant="subtitle2" sx={{ mt: 0.25, lineHeight: 1.5 }}>
          {message}
        </Typography>
      </Box>
    </Box>
  );
}
