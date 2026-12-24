import { Fragment, useId, useState, type ReactNode } from "react";
import { Box, ButtonBase, Typography } from "@mui/material";
import {
  alpha,
  useTheme,
  type SxProps,
  type Theme,
} from "@mui/material/styles";
import ExpandMoreRoundedIcon from "@mui/icons-material/ExpandMoreRounded";
import { useTranslation } from "react-i18next";

export interface TechnicalDetailRow {
  key: string;
  label: string;
  value: ReactNode;
  mono?: boolean;
}

export interface TechnicalDetailSection {
  key: string;
  title?: string;
  rows: TechnicalDetailRow[];
}

interface TechnicalDetailsProps {
  sections: TechnicalDetailSection[];
  sx?: SxProps<Theme>;
}

const hasValue = (value: ReactNode) =>
  value !== null && value !== undefined && value !== "";

export default function TechnicalDetails({
  sections,
  sx,
}: TechnicalDetailsProps) {
  const theme = useTheme();
  const { t } = useTranslation(["models"]);
  const [open, setOpen] = useState(false);
  const panelId = useId();

  const visible = sections
    .map((section) => ({
      ...section,
      rows: section.rows.filter((row) => hasValue(row.value)),
    }))
    .filter((section) => section.rows.length > 0);

  if (visible.length === 0) return null;

  return (
    <Box sx={sx}>
      <ButtonBase
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-controls={panelId}
        sx={{
          display: "inline-flex",
          alignItems: "center",
          gap: 1,
          px: 1,
          py: 0.5,
          borderRadius: 1,
          fontFamily: theme.typography.fontFamily,
          fontSize: "subtitle2.fontSize",
          fontWeight: 600,
          color: "text.secondary",
          "&:hover": { color: "text.primary" },
          "&.Mui-focusVisible": {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: 1,
          },
        }}
      >
        <ExpandMoreRoundedIcon
          sx={{
            fontSize: 18,
            transform: open ? "rotate(180deg)" : "none",
            transition: theme.transitions.create("transform", {
              duration: theme.transitions.duration.shortest,
            }),
          }}
        />
        {t("models:label.technicalDetails")}
      </ButtonBase>
      {open && (
        <Box
          id={panelId}
          sx={{
            mt: 1.5,
            maxHeight: 280,
            overflowY: "auto",
            borderRadius: 2,
            border: `1px solid ${theme.palette.divider}`,
            bgcolor: alpha(theme.palette.text.primary, 0.03),
          }}
        >
          {visible.map((section, index) => (
            <Box
              key={section.key}
              sx={{
                px: 3,
                py: 2.5,
                borderTop:
                  index > 0 ? `1px solid ${theme.palette.divider}` : "none",
              }}
            >
              {section.title && (
                <Typography
                  variant="subtitle2"
                  sx={{
                    mb: 1.5,
                    fontWeight: 700,
                    overflowWrap: "anywhere",
                  }}
                >
                  {section.title}
                </Typography>
              )}
              <Box
                component="dl"
                sx={{
                  m: 0,
                  display: "grid",
                  gridTemplateColumns:
                    "minmax(120px, max-content) minmax(0, 1fr)",
                  columnGap: 4,
                  rowGap: 1.25,
                }}
              >
                {section.rows.map((row) => (
                  <Fragment key={row.key}>
                    <Box
                      component="dt"
                      sx={{
                        fontSize: "body2.fontSize",
                        color: "text.secondary",
                      }}
                    >
                      {row.label}
                    </Box>
                    <Box
                      component="dd"
                      sx={{
                        m: 0,
                        fontSize: "subtitle2.fontSize",
                        fontWeight: 600,
                        color: "text.primary",
                        fontFamily: row.mono ? "fontFamilyMono" : undefined,
                        overflowWrap: "anywhere",
                      }}
                    >
                      {row.value}
                    </Box>
                  </Fragment>
                ))}
              </Box>
            </Box>
          ))}
        </Box>
      )}
    </Box>
  );
}
