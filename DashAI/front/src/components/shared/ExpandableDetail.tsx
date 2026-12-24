import { useId, useState } from "react";
import { Box, ButtonBase } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import ExpandMoreRoundedIcon from "@mui/icons-material/ExpandMoreRounded";
import { useTranslation } from "react-i18next";
import redactPaths from "../../utils/redactPaths";

interface ExpandableDetailProps {
  text: string | null | undefined;
  align?: "start" | "center";
}

export default function ExpandableDetail({
  text,
  align = "start",
}: ExpandableDetailProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const shown = redactPaths(text ?? "").trim();
  if (!shown) return null;

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        alignItems: align === "center" ? "center" : "flex-start",
        gap: 1,
        width: "100%",
        minWidth: 0,
      }}
    >
      <ButtonBase
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-controls={panelId}
        sx={{
          display: "inline-flex",
          alignItems: "center",
          gap: 0.5,
          px: 0.5,
          borderRadius: 1,
          fontFamily: theme.typography.fontFamily,
          fontSize: "body2.fontSize",
          fontWeight: 600,
          color: "primary.main",
          "&:hover": { textDecoration: "underline" },
          "&.Mui-focusVisible": {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: 1,
          },
        }}
      >
        <ExpandMoreRoundedIcon
          sx={{
            fontSize: 16,
            transform: open ? "rotate(180deg)" : "none",
            transition: theme.transitions.create("transform", {
              duration: theme.transitions.duration.shortest,
            }),
          }}
        />
        {open ? t("common:hideDetails") : t("common:showDetails")}
      </ButtonBase>
      {open && (
        <Box
          id={panelId}
          sx={{
            width: "100%",
            maxHeight: 180,
            overflowY: "auto",
            px: 2,
            py: 1.5,
            borderRadius: 1.5,
            border: `1px solid ${theme.palette.divider}`,
            bgcolor: alpha(theme.palette.text.primary, 0.03),
            fontFamily: "fontFamilyMono",
            fontSize: "code.fontSize",
            lineHeight: 1.5,
            color: "text.secondary",
            textAlign: "left",
            whiteSpace: "pre-wrap",
            overflowWrap: "anywhere",
          }}
        >
          {shown}
        </Box>
      )}
    </Box>
  );
}
