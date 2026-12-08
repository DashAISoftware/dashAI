import { useState } from "react";
import {
  Dialog,
  Typography,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Chip,
  Card,
  CardContent,
  Box,
} from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import { useTranslation } from "react-i18next";
import DialogHeader from "../shared/DialogHeader";
import { useGenerative } from "./GenerativeContext";
import { useTaskDisplayName } from "../../hooks/generative/useTaskDisplayName";

export default function SessionHistoryModal({
  historyChanges,
  taskName,
  open,
  setOpen,
}) {
  const [expanded, setExpanded] = useState(false);
  const { t } = useTranslation(["generative", "common"]);
  const { modelLabel } = useGenerative() ?? {};
  const taskLabel = useTaskDisplayName(taskName);
  const shownValue = (change, value) =>
    change.parameter === "model" && modelLabel
      ? modelLabel(value)
      : String(value);

  const handleClose = () => setOpen(false);

  const handleChange = (panel) => (event, isExpanded) => {
    setExpanded(isExpanded ? panel : false);
  };

  return (
    <Dialog
      open={open}
      onClose={handleClose}
      fullWidth
      maxWidth="sm"
      slotProps={{ paper: { sx: { maxWidth: 600 } } }}
    >
      <DialogHeader title="Change History" onClose={handleClose}>
        <Chip
          label={taskLabel}
          variant="outlined"
          size="small"
          sx={{ mt: "2px" }}
        />
      </DialogHeader>

      {/* Content */}
      <Box
        sx={{
          p: 3,
          display: "flex",
          flexDirection: "column",
          gap: 2,
          overflowY: "auto",
        }}
      >
        <Typography variant="body2" color="text.secondary">
          {t("generative:label.parameterChangeHistory")}
        </Typography>

        {historyChanges?.map((event) => (
          <Accordion
            key={event.id}
            expanded={expanded === event.id}
            onChange={handleChange(event.id)}
            sx={{
              bgcolor: "background.paper",
              "&:before": { display: "none" },
            }}
          >
            <AccordionSummary
              expandIcon={<ExpandMoreIcon />}
              sx={{
                "&:hover": {
                  bgcolor: "action.hover",
                  borderRadius: 1,
                },
              }}
            >
              <Box
                sx={{
                  display: "flex",
                  flexDirection: { xs: "column", sm: "row" },
                  alignItems: { xs: "flex-start", sm: "center" },
                  gap: { xs: 1, sm: 4 },
                  width: "100%",
                }}
              >
                <Typography variant="caption" color="text.secondary">
                  {new Date(event.timestamp).toLocaleString()}
                </Typography>
                <Typography variant="body1" sx={{ flexGrow: 1 }}>
                  {event.description}
                </Typography>
                <Chip
                  label={`${event.changes.length} changes`}
                  size="small"
                  color="primary"
                  sx={{ height: 24 }}
                />
              </Box>
            </AccordionSummary>
            <AccordionDetails sx={{ pt: 2, pb: 4 }}>
              <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
                {event.changes.map((change, index) => (
                  <Card
                    key={`${event.id}-change-${index}`}
                    variant="outlined"
                    sx={{
                      bgcolor: "background.default",
                      borderColor: "divider",
                    }}
                  >
                    <CardContent
                      sx={{
                        p: 4,
                        "&:last-child": { pb: 4 },
                        overflowX: "auto",
                      }}
                    >
                      <Box
                        sx={{
                          display: "grid",
                          gridTemplateColumns: {
                            xs: "1fr",
                            sm: "1fr auto auto",
                          },
                          gap: 4,
                          alignItems: "center",
                        }}
                      >
                        <Typography variant="body1" fontWeight="medium">
                          {change.parameter}
                        </Typography>
                        <Box
                          sx={{
                            display: "flex",
                            alignItems: "center",
                            gap: 2,
                          }}
                        >
                          <Typography variant="body2" color="text.secondary">
                            {t("common:from")}:
                          </Typography>
                          <Chip
                            label={shownValue(change, change.oldValue)}
                            variant="outlined"
                            size="small"
                          />
                        </Box>
                        <Box
                          sx={{
                            display: "flex",
                            alignItems: "center",
                            gap: 2,
                          }}
                        >
                          <Typography variant="body2" color="text.secondary">
                            {t("common:to")}:
                          </Typography>
                          <Chip
                            label={shownValue(change, change.newValue)}
                            color="primary"
                            size="small"
                          />
                        </Box>
                      </Box>
                    </CardContent>
                  </Card>
                ))}
              </Box>
            </AccordionDetails>
          </Accordion>
        ))}
      </Box>
    </Dialog>
  );
}
