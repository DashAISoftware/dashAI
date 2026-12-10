import { useEffect, useMemo, useState, type ComponentType } from "react";
import { Box, Dialog, TextField, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import TransformIcon from "@mui/icons-material/Transform";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import NoteBox from "../NoteBox";
import StepperNavigationFooter from "../../shared/StepperNavigationFooter";
import FormSchemaFieldCard from "../../shared/FormSchemaFieldCard";
import DialogHeaderView from "../../shared/DialogHeader";
import { generateSequentialName as generateNameJs } from "../../../utils/nameGenerator";
import { describeItemScope as describeJs } from "./documentItems";
import { dialogSurfaceSx, iconTileSx } from "../../../styles/surfaces";
import useComponentDisplayNames from "../../../hooks/useComponentDisplayNames";

interface AppliedConverter {
  id: number;
  converter: string;
  parameters?: { scope?: { columns?: unknown[] } };
}

interface SaveDocumentModalProps {
  open: boolean;
  onClose: () => void;
  onSave: (name: string) => void;
  appliedConverters: AppliedConverter[];
  existingDocuments: { name: string }[];
  saving?: boolean;
}

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  title: string;
  onClose?: () => void;
  closeDisabled?: boolean;
}>;

const generateSequentialName = generateNameJs as unknown as (options: {
  base: string;
  items: { name: string }[];
  spaced?: boolean;
}) => { defaultName: string };

const describeItemScope = describeJs as unknown as (
  t: TFunction,
  column: unknown,
) => string;

export default function SaveDocumentModal({
  open,
  onClose,
  onSave,
  appliedConverters,
  existingDocuments,
  saving = false,
}: SaveDocumentModalProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const [name, setName] = useState("");
  const displayName = useComponentDisplayNames(
    appliedConverters.map((converter) => converter.converter),
  );
  const { defaultName } = useMemo(
    () =>
      generateSequentialName({
        base: t("common:defaultName.document"),
        items: existingDocuments,
        spaced: true,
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
      slotProps={{ paper: { sx: [dialogSurfaceSx(theme), { maxWidth: 560 }] } }}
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
        <FormSchemaFieldCard label={t("datasets:document.documentName")}>
          <TextField
            fullWidth
            size="small"
            value={name}
            onChange={(event) => setName(event.target.value)}
            error={Boolean(nameError)}
            helperText={nameError}
            disabled={saving}
            slotProps={{
              htmlInput: { "aria-label": t("datasets:document.documentName") },
            }}
          />
        </FormSchemaFieldCard>
        <Typography sx={{ fontSize: 13.5, fontWeight: 700 }}>
          {t("datasets:notebook.appliedSteps")}
        </Typography>
      </Box>
      <Box
        sx={{ px: 3, pb: 2, pt: 1.5, overflowY: "auto", flex: 1, minHeight: 0 }}
      >
        {appliedConverters.length === 0 ? (
          <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
            {t("datasets:label.noTransformationsApplied")}
          </Typography>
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
            }}
          >
            {appliedConverters.map((converter, index) => (
              <Box
                component="li"
                key={converter.id}
                sx={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: 2.5,
                  px: 3,
                  py: 2.5,
                  borderTop:
                    index === 0 ? "none" : `1px solid ${theme.palette.divider}`,
                }}
              >
                <Typography
                  sx={{
                    minWidth: 20,
                    pt: 0.75,
                    fontFamily: '"Geist Mono", monospace',
                    fontSize: 11.5,
                    fontWeight: 600,
                    color: "text.secondary",
                  }}
                >
                  {String(index + 1).padStart(2, "0")}
                </Typography>
                <Box sx={iconTileSx(theme, theme.palette.accent.purple, 28)}>
                  <TransformIcon sx={{ fontSize: 16 }} />
                </Box>
                <Box sx={{ minWidth: 0 }}>
                  <Typography sx={{ fontSize: 13.5, fontWeight: 600 }}>
                    {displayName(converter.converter)}
                  </Typography>
                  <Typography
                    sx={{
                      mt: 0.5,
                      fontSize: 12,
                      color: "text.secondary",
                      whiteSpace: "pre-line",
                    }}
                  >
                    {(converter.parameters?.scope?.columns ?? [])
                      .map((column) => describeItemScope(t, column))
                      .join("\n")}
                  </Typography>
                </Box>
              </Box>
            ))}
          </Box>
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
