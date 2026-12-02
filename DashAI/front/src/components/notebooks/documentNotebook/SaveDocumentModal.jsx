import { useEffect, useMemo, useState } from "react";
import PropTypes from "prop-types";
import {
  Box,
  List,
  ListItem,
  ListItemText,
  Dialog,
  TextField,
  Typography,
} from "@mui/material";
import { Transform } from "@mui/icons-material";
import { useTranslation } from "react-i18next";
import NoteBox from "../NoteBox";
import StepperNavigationFooter from "../../shared/StepperNavigationFooter";
import { generateSequentialName } from "../../../utils/nameGenerator";
import { describeItemScope } from "./documentItems";
import DialogHeader from "../../shared/DialogHeader";

export default function SaveDocumentModal({
  open,
  onClose,
  onSave,
  appliedConverters,
  existingDocuments,
  saving = false,
}) {
  const { t } = useTranslation(["datasets", "common"]);
  const [name, setName] = useState("");

  const { defaultName } = useMemo(
    () =>
      generateSequentialName({
        base: t("common:defaultName.document"),
        items: existingDocuments,
      }),
    [existingDocuments, open, t],
  );

  useEffect(() => {
    if (open) setName(defaultName);
  }, [open]);

  const trimmed = name.trim();
  const nameError = !trimmed
    ? t("common:nameRequired")
    : existingDocuments.some((document) => document.name === trimmed)
      ? t("datasets:document.nameExists")
      : null;

  return (
    <Dialog
      open={open}
      onClose={() => {}}
      fullWidth
      maxWidth="sm"
      slotProps={{ paper: { sx: { maxWidth: 560 } } }}
    >
      <DialogHeader
        title={t("datasets:documentNotebook.saveDocumentTitle")}
        onClose={onClose}
        closeDisabled={saving}
      />

      <Box
        sx={{
          px: 3,
          pt: 3,
          display: "flex",
          flexDirection: "column",
          gap: 3,
          flexShrink: 0,
        }}
      >
        <NoteBox message={t("datasets:documentNotebook.saveDocumentNote")} />
        <TextField
          fullWidth
          label={t("datasets:document.documentName")}
          value={name}
          onChange={(event) => setName(event.target.value)}
          error={Boolean(nameError)}
          helperText={nameError}
          disabled={saving}
        />
        <Typography variant="subtitle2">
          {t("datasets:label.appliedTransformations")}
        </Typography>
      </Box>

      <Box sx={{ px: 3, pb: 2, overflowY: "auto", flex: 1, minHeight: 0 }}>
        {appliedConverters.length === 0 ? (
          <Typography variant="body2" color="text.secondary">
            {t("datasets:label.noTransformationsApplied")}
          </Typography>
        ) : (
          <List dense>
            {appliedConverters.map((converter, index) => (
              <ListItem
                key={converter.id}
                divider={index < appliedConverters.length - 1}
                sx={{ gap: 2 }}
              >
                <Transform color="primary" fontSize="small" />
                <ListItemText
                  primary={converter.converter}
                  secondary={(converter.parameters?.scope?.columns ?? [])
                    .map((column) => describeItemScope(t, column))
                    .join(" | ")}
                />
              </ListItem>
            ))}
          </List>
        )}
      </Box>

      <Box sx={{ px: 3, pb: 3, flexShrink: 0 }}>
        <StepperNavigationFooter
          onBack={onClose}
          onNext={() => onSave(trimmed)}
          nextDisabled={Boolean(nameError) || saving}
          backLabel={t("common:cancel")}
          nextLabel={t("common:save")}
          variant="save"
        />
      </Box>
    </Dialog>
  );
}

SaveDocumentModal.propTypes = {
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
  onSave: PropTypes.func.isRequired,
  appliedConverters: PropTypes.arrayOf(PropTypes.object).isRequired,
  existingDocuments: PropTypes.arrayOf(PropTypes.object).isRequired,
  saving: PropTypes.bool,
};
