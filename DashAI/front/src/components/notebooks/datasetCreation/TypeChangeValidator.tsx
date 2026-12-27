import {
  useEffect,
  useId,
  useRef,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import { Box, Dialog, DialogActions, DialogContent } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import RuleRoundedIcon from "@mui/icons-material/RuleRounded";
import CheckCircleOutlineRoundedIcon from "@mui/icons-material/CheckCircleOutlineRounded";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import { useTranslation } from "react-i18next";
import { validateTypeChanges } from "../../../api/datasets";
import DialogHeaderView from "../../shared/DialogHeader";
import DashButton from "../../shared/DashButton";
import Callout from "../../shared/Callout";
import LoadingText from "../../shared/LoadingText";
import OperationState from "../../models/runResults/OperationState";
import redactPaths from "../../../utils/redactPaths";
import { dialogSurfaceSx, iconTileSx } from "../../../styles/surfaces";
import type { TypeChange } from "./PreviewDatasetTable";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: string;
  icon?: ReactNode;
  onClose?: () => void;
}>;

interface ValidationResult {
  valid: boolean;
  errors: Record<string, string>;
  warnings: Record<string, string>;
  resolved_dtypes?: Record<string, string>;
  requestFailed?: string;
}

const withResolvedDtypes = (
  typeChanges: Record<string, TypeChange>,
  validationResult: ValidationResult | null,
) => {
  const resolved = validationResult?.resolved_dtypes || {};
  return Object.fromEntries(
    Object.entries(typeChanges).map(([column, change]) => [
      column,
      resolved[column] ? { ...change, new_dtype: resolved[column] } : change,
    ]),
  );
};

function ColumnList({ items }: { items: Record<string, string> }) {
  return (
    <Box
      component="dl"
      sx={{
        m: 0,
        mt: 2,
        display: "grid",
        gridTemplateColumns: "minmax(0, max-content) minmax(0, 1fr)",
        columnGap: 3,
        rowGap: 1.5,
        fontSize: "subtitle2.fontSize",
      }}
    >
      {Object.entries(items).map(([column, message]) => (
        <Box key={column} sx={{ display: "contents" }}>
          <Box
            component="dt"
            sx={{
              fontFamily: "fontFamilyMono",
              fontWeight: 600,
              color: "text.primary",
              overflowWrap: "anywhere",
            }}
          >
            {column}
          </Box>
          <Box
            component="dd"
            sx={{ m: 0, color: "text.secondary", overflowWrap: "anywhere" }}
          >
            {redactPaths(String(message))}
          </Box>
        </Box>
      ))}
    </Box>
  );
}

interface TypeChangeValidatorProps {
  open: boolean;
  onClose: () => void;
  onConfirm: (changes: Record<string, TypeChange>) => void;
  file: File | null;
  typeChanges: Record<string, TypeChange>;
  params: Record<string, unknown>;
}

export function TypeChangeValidator({
  open,
  onClose,
  onConfirm,
  file,
  typeChanges,
  params,
}: TypeChangeValidatorProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const titleId = useId();
  const [validating, setValidating] = useState(false);
  const [result, setResult] = useState<ValidationResult | null>(null);

  const latest = useRef({ file, typeChanges, params });

  useEffect(() => {
    latest.current = { file, typeChanges, params };
  });

  useEffect(() => {
    if (!open) return undefined;
    let cancelled = false;
    setResult(null);
    const {
      file: currentFile,
      typeChanges: changes,
      params: config,
    } = latest.current;
    if (!currentFile) {
      setResult({ valid: true, errors: {}, warnings: {} });
      return undefined;
    }
    setValidating(true);
    const formData = new FormData();
    formData.append("file", currentFile);
    formData.append("type_changes", JSON.stringify(changes));
    formData.append("params", JSON.stringify(config));
    validateTypeChanges(formData)
      .then((data) => {
        if (!cancelled) setResult(data as ValidationResult);
      })
      .catch((error: Error) => {
        if (!cancelled)
          setResult({
            valid: false,
            errors: {},
            warnings: {},
            requestFailed: error.message,
          });
      })
      .finally(() => {
        if (!cancelled) setValidating(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open]);

  const errors = result?.errors ?? {};
  const warnings = result?.warnings ?? {};

  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth="sm"
      fullWidth
      aria-labelledby={titleId}
      slotProps={{ paper: { sx: dialogSurfaceSx(theme) } }}
    >
      <DialogHeader
        id={titleId}
        title={t("datasets:label.validateTypeChanges")}
        icon={
          <Box sx={iconTileSx(theme, theme.palette.primary.main, 36)}>
            <RuleRoundedIcon sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onClose}
      />
      <DialogContent sx={{ px: 6, pb: 5 }}>
        {validating && (
          <OperationState kind="running">
            <LoadingText>
              {t("datasets:label.validatingTypeChanges")}
            </LoadingText>
          </OperationState>
        )}
        {!validating && result && (
          <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
            {result.valid ? (
              <Callout
                tone={theme.palette.success.main}
                Icon={CheckCircleOutlineRoundedIcon}
                title={t("datasets:label.allTypeChangesValid")}
              />
            ) : (
              <Callout
                tone={theme.palette.error.main}
                Icon={ErrorOutlineRoundedIcon}
                title={t("datasets:label.someTypeChangesCannotBeApplied")}
              >
                {result.requestFailed ? (
                  <Box
                    sx={{
                      mt: 1,
                      fontSize: "subtitle2.fontSize",
                      color: "text.secondary",
                    }}
                  >
                    {t("datasets:label.validationRequestFailed", {
                      error: redactPaths(result.requestFailed),
                    })}
                  </Box>
                ) : (
                  <ColumnList items={errors} />
                )}
              </Callout>
            )}
            {Object.keys(warnings).length > 0 && (
              <Callout
                tone={theme.palette.warning.main}
                Icon={WarningAmberRoundedIcon}
                title={t("datasets:label.typeChangeWarnings")}
              >
                <ColumnList items={warnings} />
              </Callout>
            )}
          </Box>
        )}
      </DialogContent>
      <DialogActions
        sx={{
          gap: 2,
          px: 6,
          py: 3.5,
          bgcolor: "background.box",
          borderTop: `1px solid ${theme.palette.ui.border}`,
          "& > :not(style) ~ :not(style)": { ml: 0 },
        }}
      >
        <DashButton tone="secondary" onClick={onClose} autoFocus>
          {t("common:cancel")}
        </DashButton>
        <DashButton
          tone="primary"
          onClick={() => onConfirm(withResolvedDtypes(typeChanges, result))}
          disabled={!result?.valid || validating}
        >
          {t("datasets:button.applyChanges")}
        </DashButton>
      </DialogActions>
    </Dialog>
  );
}
