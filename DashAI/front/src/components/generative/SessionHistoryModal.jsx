import { useState } from "react";
import {
  Modal,
  IconButton,
  Typography,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Chip,
  Card,
  CardContent,
  Box,
} from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import { useGenerative } from "./GenerativeContext";
import { useTranslation } from "react-i18next";
import { getDateLocale } from "../../utils/localize";

export default function SessionHistoryModal({
  historyChanges,
  taskName,
  open,
  setOpen,
}) {
  const [expanded, setExpanded] = useState(false);
  const { t, i18n } = useTranslation(["generative", "common"]);
  const dateLocale = getDateLocale(i18n.language);

  const handleClose = () => setOpen(false);

  const handleChange = (panel) => (event, isExpanded) => {
    setExpanded(isExpanded ? panel : false);
  };

  const { tasks } = useGenerative();
  const taskDisplayName =
    tasks?.find((task) => task.name === taskName)?.display_name || taskName;

  return (
    <Modal open={open} onClose={handleClose}>
      <Box
        sx={{
          position: "absolute",
          top: "50%",
          left: "50%",
          transform: "translate(-50%, -50%)",
          width: { xs: "90%", sm: 600 },
          maxHeight: "80vh",
          bgcolor: "background.paper",
          borderRadius: 2,
          boxShadow: 12,
          p: 0,
          outline: "none",
          display: "flex",
          flexDirection: "column",
        }}
      >
        {/* Header */}
        <Box
          sx={{
            p: 2,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            borderBottom: "1px solid rgba(255, 255, 255, 0.1)",
          }}
        >
          <Box display="flex" alignItems="center" gap={2}>
            <Typography variant="h6">
              {t("generative:label.changeHistory")}
            </Typography>
            <Chip
              label={taskDisplayName}
              variant="outlined"
              size="small"
              sx={{ ml: 2 }}
            />
          </Box>
          <IconButton
            onClick={handleClose}
            size="small"
            sx={{ color: "text.secondary" }}
          >
            <CloseIcon />
          </IconButton>
        </Box>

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
                    {new Date(event.timestamp).toLocaleString(dateLocale)}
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
                              label={change.oldValue.toString()}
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
                              label={change.newValue.toString()}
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
      </Box>
    </Modal>
  );
}
