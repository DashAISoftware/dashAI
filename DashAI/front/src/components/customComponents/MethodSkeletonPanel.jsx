import React from "react";
import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Box,
  Button,
  Chip,
  Divider,
  Stack,
  Typography,
} from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import AddIcon from "@mui/icons-material/Add";
import { useTranslation } from "react-i18next";

function MethodSkeletonPanel({ baseInfo, onInsert }) {
  const { t } = useTranslation("customComponents");

  if (!baseInfo) {
    return (
      <Box p={2}>
        <Typography variant="body2" color="text.secondary">
          {t("skeletonPanel.empty")}
        </Typography>
      </Box>
    );
  }

  const abstractMethods = baseInfo.abstract_methods ?? [];
  const overridableMethods = baseInfo.overridable_methods ?? [];

  return (
    <Box sx={{ p: 1, overflowY: "auto", height: "100%" }}>
      {abstractMethods.length > 0 && (
        <>
          <Typography variant="subtitle2" gutterBottom>
            {t("skeletonPanel.abstractTitle")}
          </Typography>
          <Typography
            variant="caption"
            color="text.secondary"
            display="block"
            mb={1}
          >
            {t("skeletonPanel.abstractHelp")}
          </Typography>
        </>
      )}

      <Stack spacing={1}>
        {abstractMethods.map((m) => (
          <Accordion key={m.name} disableGutters>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>
              <Box display="flex" alignItems="center" gap={1} width="100%">
                <Chip size="small" color="primary" label="abstract" />
                <Typography
                  variant="body2"
                  sx={{ fontFamily: "monospace", flexGrow: 1 }}
                >
                  {m.name}
                </Typography>
              </Box>
            </AccordionSummary>
            <AccordionDetails>
              <Typography
                variant="caption"
                sx={{
                  fontFamily: "monospace",
                  display: "block",
                  mb: 1,
                  whiteSpace: "pre-wrap",
                }}
              >
                def {m.name}
                {m.signature}
              </Typography>
              <Divider sx={{ my: 1 }} />
              <Typography
                variant="body2"
                color="text.secondary"
                sx={{ whiteSpace: "pre-wrap" }}
              >
                {m.docstring || t("skeletonPanel.noDocstring")}
              </Typography>
            </AccordionDetails>
          </Accordion>
        ))}
      </Stack>

      {overridableMethods.length > 0 && (
        <>
          <Typography variant="subtitle2" gutterBottom sx={{ mt: 2 }}>
            {t("skeletonPanel.overridableTitle")}
          </Typography>
          <Typography
            variant="caption"
            color="text.secondary"
            display="block"
            mb={1}
          >
            {t("skeletonPanel.overridableHelp")}
          </Typography>
          <Stack spacing={1}>
            {overridableMethods.map((m) => (
              <Accordion key={m.name} disableGutters>
                <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                  <Box display="flex" alignItems="center" gap={1} width="100%">
                    <Typography
                      variant="body2"
                      sx={{ fontFamily: "monospace", flexGrow: 1 }}
                    >
                      {m.name}
                    </Typography>
                    <Chip
                      size="small"
                      variant="outlined"
                      label={m.defined_in}
                    />
                  </Box>
                </AccordionSummary>
                <AccordionDetails>
                  <Typography
                    variant="caption"
                    sx={{
                      fontFamily: "monospace",
                      display: "block",
                      mb: 1,
                      whiteSpace: "pre-wrap",
                    }}
                  >
                    def {m.name}
                    {m.signature}
                  </Typography>
                  <Divider sx={{ my: 1 }} />
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ whiteSpace: "pre-wrap" }}
                  >
                    {m.docstring || t("skeletonPanel.noDocstring")}
                  </Typography>
                  {onInsert && (
                    <Button
                      size="small"
                      startIcon={<AddIcon />}
                      onClick={() => onInsert(m.stub)}
                      sx={{ mt: 1 }}
                    >
                      {t("skeletonPanel.insert")}
                    </Button>
                  )}
                </AccordionDetails>
              </Accordion>
            ))}
          </Stack>
        </>
      )}

      {baseInfo.class_attributes?.length > 0 && (
        <>
          <Typography variant="subtitle2" gutterBottom sx={{ mt: 2 }}>
            {t("skeletonPanel.attrsTitle")}
          </Typography>
          <Stack spacing={0.5}>
            {baseInfo.class_attributes.map((a) => (
              <Box key={a.name} display="flex" alignItems="baseline" gap={1}>
                <Typography variant="body2" sx={{ fontFamily: "monospace" }}>
                  {a.name}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  : {a.type}
                </Typography>
              </Box>
            ))}
          </Stack>
        </>
      )}
    </Box>
  );
}

export default MethodSkeletonPanel;
