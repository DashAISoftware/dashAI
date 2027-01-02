import { useState, type ComponentType, type ReactNode } from "react";
import { Box, ButtonBase, Collapse, Dialog, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ExpandMoreRoundedIcon from "@mui/icons-material/ExpandMoreRounded";
import EastRoundedIcon from "@mui/icons-material/EastRounded";
import { useTranslation } from "react-i18next";
import DialogHeaderView from "../shared/DialogHeader";
import { dialogSurfaceSx } from "../../styles/surfaces";
import { formatDate as formatDateJs } from "../../pages/results/constants/formatDate";
import { useTaskDisplayName as useTaskDisplayNameJs } from "../../hooks/generative/useTaskDisplayName";
import {
  formatParamValue,
  propertyLabel,
  useGenerativeSlice,
  type HistoryChange,
  type HistoryEvent,
} from "./generativeTypes";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  title: ReactNode;
  subtitle?: ReactNode;
  onClose?: () => void;
}>;
const formatDate = formatDateJs as unknown as (value: unknown) => string;
const useTaskDisplayName = useTaskDisplayNameJs as unknown as (
  name?: string | null,
) => string;

const MODEL_KEY = "model";

interface SessionHistoryModalProps {
  historyChanges: HistoryEvent[];
  taskName?: string | null;
  modelName?: string | null;
  open: boolean;
  setOpen: (open: boolean) => void;
}

export default function SessionHistoryModal({
  historyChanges,
  taskName,
  modelName,
  open,
  setOpen,
}: SessionHistoryModalProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative", "common", "configurableObject"]);
  const { models, modelLabel } = useGenerativeSlice();
  const taskLabel = useTaskDisplayName(taskName);
  const [expanded, setExpanded] = useState<number | null>(null);
  const events = historyChanges ?? [];
  const properties =
    models.find((model) => model.name === modelName)?.schema?.properties ?? {};

  const label = (change: HistoryChange) =>
    change.parameter === MODEL_KEY
      ? t("common:model")
      : propertyLabel(change.parameter, properties[change.parameter]);
  const shown = (change: HistoryChange, value: unknown) =>
    change.parameter === MODEL_KEY && typeof value === "string"
      ? modelLabel(value)
      : formatParamValue(value, t, properties[change.parameter]);

  const close = () => setOpen(false);

  return (
    <Dialog
      open={open}
      onClose={close}
      fullWidth
      maxWidth="sm"
      slotProps={{ paper: { sx: [dialogSurfaceSx, { maxWidth: 640 }] } }}
    >
      <DialogHeader
        title={t("generative:chat.history")}
        subtitle={taskLabel}
        onClose={close}
      />
      <Box
        sx={{
          px: 6,
          pt: 1,
          pb: 6,
          overflowY: "auto",
          display: "flex",
          flexDirection: "column",
          gap: 3,
        }}
      >
        <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
          {t("generative:label.parameterChangeHistory")}
        </Typography>
        {events.length === 0 ? (
          <Box
            sx={{
              py: 6,
              textAlign: "center",
              fontSize: "subtitle2.fontSize",
              color: "text.secondary",
              border: `1px dashed ${theme.palette.ui.borderMed}`,
              borderRadius: `${theme.layout.radius.surface}px`,
            }}
          >
            {t("generative:history.empty")}
          </Box>
        ) : (
          <Box
            component="ol"
            sx={{
              listStyle: "none",
              m: 0,
              p: 0,
              border: `1px solid ${theme.palette.ui.borderMed}`,
              borderRadius: `${theme.layout.radius.surface}px`,
              overflow: "hidden",
              bgcolor: "background.paper",
            }}
          >
            {events.map((event, index) => {
              const isOpen = expanded === event.id;
              return (
                <Box
                  component="li"
                  key={event.id}
                  sx={{
                    borderTop:
                      index > 0 ? `1px solid ${theme.palette.divider}` : "none",
                  }}
                >
                  <ButtonBase
                    aria-expanded={isOpen}
                    onClick={() => setExpanded(isOpen ? null : event.id)}
                    sx={{
                      width: "100%",
                      display: "flex",
                      alignItems: "center",
                      gap: 3,
                      px: 4,
                      py: 3,
                      textAlign: "left",
                      "&:hover": { bgcolor: "action.hover" },
                      "&.Mui-focusVisible": {
                        outline: `2px solid ${theme.palette.primary.main}`,
                        outlineOffset: -2,
                      },
                    }}
                  >
                    <Box sx={{ flex: 1, minWidth: 0 }}>
                      <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
                        {formatDate(event.timestamp)}
                      </Typography>
                      {event.description && (
                        <Typography
                          variant="subtitle2"
                          sx={{ color: "text.secondary" }}
                        >
                          {event.description}
                        </Typography>
                      )}
                    </Box>
                    <Typography
                      component="p"
                      variant="code"
                      sx={{
                        color: "text.secondary",
                      }}
                    >
                      {t("generative:history.changes", {
                        count: event.changes.length,
                      })}
                    </Typography>
                    <ExpandMoreRoundedIcon
                      sx={{
                        fontSize: 20,
                        color: "text.secondary",
                        transform: isOpen ? "rotate(180deg)" : "none",
                        transition: `transform ${theme.layout.motion.base} ${theme.layout.motion.easing}`,
                      }}
                    />
                  </ButtonBase>
                  <Collapse in={isOpen} unmountOnExit>
                    <Box
                      sx={{
                        px: 4,
                        pb: 3,
                        display: "grid",
                        gridTemplateColumns:
                          "minmax(0, 1fr) minmax(0, 1fr) auto minmax(0, 1fr)",
                        alignItems: "center",
                        columnGap: 3,
                        rowGap: 2,
                      }}
                    >
                      {event.changes.map((change, position) => (
                        <Box
                          key={`${event.id}-${position}`}
                          sx={{ display: "contents" }}
                        >
                          <Typography
                            variant="subtitle2"
                            sx={{ color: "text.secondary" }}
                          >
                            {label(change)}
                          </Typography>
                          <Typography
                            variant="subtitle2"
                            title={t("common:from")}
                            sx={{
                              fontFamily: "fontFamilyMono",
                              color: "text.secondary",
                              overflowWrap: "anywhere",
                            }}
                          >
                            {shown(change, change.oldValue)}
                          </Typography>
                          <EastRoundedIcon
                            aria-label={t("common:to")}
                            sx={{ fontSize: 16, color: "text.disabled" }}
                          />
                          <Typography
                            variant="subtitle2"
                            sx={{
                              fontFamily: "fontFamilyMono",
                              fontWeight: 600,
                              overflowWrap: "anywhere",
                            }}
                          >
                            {shown(change, change.newValue)}
                          </Typography>
                        </Box>
                      ))}
                    </Box>
                  </Collapse>
                </Box>
              );
            })}
          </Box>
        )}
      </Box>
    </Dialog>
  );
}
