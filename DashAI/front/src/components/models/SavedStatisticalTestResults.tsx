import { useId, type ComponentType, type ReactNode } from "react";
import {
  Box,
  Dialog,
  DialogActions,
  DialogContent,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ScienceOutlinedIcon from "@mui/icons-material/ScienceOutlined";
import { useTranslation } from "react-i18next";
import SingleTestResultView from "./SingleTestResult";
import PerRunResultsView from "./PerRunResults";
import DialogHeaderView from "../shared/DialogHeader";
import DashButton from "../shared/DashButton";
import { dialogSurfaceSx, iconTileSx } from "../../styles/surfaces";

interface SavedTestRow {
  id: number | string;
  name?: string | null;
  test_name?: string | null;
  description?: string | null;
  significant?: boolean | null;
  interpretation?: string | null;
  run_ids?: (number | string)[] | null;
  run_names?: Record<string, string> | null;
  [key: string]: unknown;
}

interface PerRunEntry {
  id: number | string;
  name: string;
  resp: SavedTestRow;
}

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: string;
  subtitle?: ReactNode;
  icon?: ReactNode;
  onClose?: () => void;
}>;

const SingleTestResult = SingleTestResultView as unknown as ComponentType<{
  result: SavedTestRow;
}>;

const PerRunResults = PerRunResultsView as unknown as ComponentType<{
  results: PerRunEntry[];
}>;

interface SavedStatisticalTestResultsProps {
  open?: boolean;
  onClose: () => void;
  group?: SavedTestRow[] | null;
  testLabel?: string;
  interpretations?: {
    significant?: string;
    not_significant?: string;
  } | null;
}

export default function SavedStatisticalTestResults({
  open = false,
  onClose,
  group,
  testLabel = "",
  interpretations,
}: SavedStatisticalTestResultsProps) {
  const theme = useTheme();
  const { t } = useTranslation(["models", "common"]);
  const titleId = useId();
  const head = group?.[0];

  if (!group || !head) return null;

  const testTitle = testLabel || head.test_name || "";
  const title = head.name || testTitle;
  const isBatch = group.length > 1;
  const interpretation =
    interpretations?.[head.significant ? "significant" : "not_significant"] ??
    head.interpretation;

  const perRunData: PerRunEntry[] = isBatch
    ? group.map((row) => {
        const runId = row.run_ids?.[0] ?? row.id;
        const runName =
          Object.values(row.run_names || {})[0] || t("models:untitledRun");
        return { id: runId, name: runName, resp: row };
      })
    : [];

  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth="md"
      fullWidth
      aria-labelledby={titleId}
      slotProps={{ paper: { sx: dialogSurfaceSx(theme) } }}
    >
      <DialogHeader
        id={titleId}
        title={title}
        subtitle={head.name && testTitle ? testTitle : null}
        icon={
          <Box sx={iconTileSx(theme, theme.palette.primary.main, 36)}>
            <ScienceOutlinedIcon sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onClose}
      />
      <DialogContent sx={{ px: 6, pb: 5 }}>
        {head.description && (
          <Typography
            variant="subtitle1"
            sx={{ mb: 3, color: "text.secondary" }}
          >
            {head.description}
          </Typography>
        )}
        {isBatch ? (
          <PerRunResults results={perRunData} />
        ) : (
          <SingleTestResult result={{ ...head, interpretation }} />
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
          {t("common:close")}
        </DashButton>
      </DialogActions>
    </Dialog>
  );
}
