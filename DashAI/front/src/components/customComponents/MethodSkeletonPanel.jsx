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

function MethodSkeletonPanel({ methods, help, emptyText, onInsert }) {
  const { t } = useTranslation("customComponents");

  if (!methods || methods.length === 0) {
    return (
      <Box p={2}>
        <Typography variant="body2" color="text.secondary">
          {emptyText}
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ p: 1, overflowY: "auto", height: "100%" }}>
      {help ? (
        <Typography
          variant="caption"
          color="text.secondary"
          display="block"
          mb={1}
          px={0.5}
        >
          {help}
        </Typography>
      ) : null}

      <Stack spacing={1}>
        {methods.map((m) => (
          <Accordion key={m.name} disableGutters>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>
              <Box display="flex" alignItems="center" gap={1} width="100%">
                <Typography
                  variant="body2"
                  sx={{ fontFamily: "monospace", flexGrow: 1 }}
                >
                  {m.name}
                </Typography>
                {m.defined_in ? (
                  <Chip size="small" variant="outlined" label={m.defined_in} />
                ) : null}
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
              {onInsert && m.stub ? (
                <Button
                  size="small"
                  startIcon={<AddIcon />}
                  onClick={() => onInsert(m.stub)}
                  sx={{ mt: 1 }}
                >
                  {t("skeletonPanel.insert")}
                </Button>
              ) : null}
            </AccordionDetails>
          </Accordion>
        ))}
      </Stack>
    </Box>
  );
}

export default MethodSkeletonPanel;
