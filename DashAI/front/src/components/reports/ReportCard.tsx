import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ComponentType,
} from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import DownloadRoundedIcon from "@mui/icons-material/DownloadRounded";
import { useTranslation } from "react-i18next";

import {
  deleteReportPlotOverride,
  getReportArtifacts,
  saveReportPlotOverride,
} from "../../api/report";
import ArtifactListView from "../shared/ArtifactList";
import { hasPlotlyArtifact, usePlotReady } from "../shared/LazyPlot";
import Callout from "../shared/Callout";
import LoadingText from "../shared/LoadingText";
import OperationCard, {
  OperationAction,
} from "../models/runResults/OperationCard";
import OperationState from "../models/runResults/OperationState";
import useJobError from "../models/runResults/useJobError";
import DeleteConfirmationModal from "../threeSectionLayout/DeleteConfirmationModal";
import { patchArtifactPayload as patchArtifactPayloadJs } from "../../utils/artifactOverrides";
import { downloadArtifact as downloadArtifactJs } from "../../utils/downloadArtifact";
import { localizePartitionLines, localizePartitions } from "./partitionLabels";

const STATUS = {
  DELIVERED: 1,
  STARTED: 2,
  FINISHED: 3,
  ERROR: 4,
  CANCELLED: 5,
};

type ReportArtifact = Record<string, unknown>;

const PARTITION_NOTE_TITLE = "Partitions not shown";

function isPartitionNote(item: ReportArtifact) {
  return item.type === "text" && item.title === PARTITION_NOTE_TITLE;
}

const ArtifactList = ArtifactListView as unknown as ComponentType<{
  items: ReportArtifact[];
  ctx: {
    onSaveOverride: (index: number, figure: unknown) => Promise<void>;
    onResetOverride: (index: number) => Promise<void>;
  };
  expanded: boolean;
  onExpandedChange: (value: boolean) => void;
  expandTitle: string;
}>;

const downloadArtifact = downloadArtifactJs as unknown as (
  artifact: ReportArtifact,
) => void;

const patchArtifactPayload = patchArtifactPayloadJs as unknown as (
  items: ReportArtifact[],
  index: number,
  payload: string,
) => ReportArtifact[];

export interface ReportRecord {
  id: number;
  report_name: string;
  status: number;
  huey_id?: string | null;
}

interface ReportCardProps {
  report: ReportRecord;
  displayName?: string;
  onDelete: (report: ReportRecord) => void;
  isHighlighted?: boolean;
}

export default function ReportCard({
  report,
  displayName,
  onDelete,
  isHighlighted = false,
}: ReportCardProps) {
  const theme = useTheme();
  const { t } = useTranslation(["reports", "common"]);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [artifacts, setArtifacts] = useState<ReportArtifact[]>([]);
  const [loading, setLoading] = useState(report.status === STATUS.FINISHED);
  const [status, setStatus] = useState(report.status);
  const failure = useJobError(report.huey_id, status === STATUS.ERROR);

  const fetchArtifacts = useCallback(async () => {
    try {
      const response = await getReportArtifacts(report.id);
      setArtifacts(response ?? []);
    } catch (error) {
      console.error("Error fetching report artifacts:", error);
    }
  }, [report.id]);

  useEffect(() => {
    setStatus(report.status);
  }, [report.status]);

  useEffect(() => {
    if (status !== STATUS.FINISHED) return;
    setLoading(true);
    fetchArtifacts().finally(() => setLoading(false));
  }, [status, fetchArtifacts]);

  const running = status === STATUS.DELIVERED || status === STATUS.STARTED;

  const handleSaveOverride = async (index: number, figure: unknown) => {
    try {
      await saveReportPlotOverride(report.id, index, figure);
      setArtifacts((prev) =>
        patchArtifactPayload(prev, index, JSON.stringify(figure)),
      );
    } catch (error) {
      console.error("Error saving report plot override:", error);
    }
  };

  const handleResetOverride = async (index: number) => {
    try {
      await deleteReportPlotOverride(report.id, index);
      await fetchArtifacts();
    } catch (error) {
      console.error("Error resetting report plot override:", error);
    }
  };

  const title = displayName || report.report_name;
  const notes = artifacts.filter(isPartitionNote);
  const shown = useMemo(
    () =>
      localizePartitions(
        artifacts.filter((item) => !isPartitionNote(item)),
        t,
      ),
    [artifacts, t],
  );
  const plotReady = usePlotReady(status === STATUS.FINISHED);
  const pending = loading || (!plotReady && hasPlotlyArtifact(shown));
  const ready = status === STATUS.FINISHED && !pending && shown.length > 0;

  return (
    <>
      <OperationCard
        id={`report-card-${report.id}`}
        title={title}
        status={status}
        highlighted={isHighlighted}
        canExpand={ready}
        onExpand={() => setExpanded(true)}
        onDelete={() => setConfirmOpen(true)}
        deleteLabel={t("reports:button.delete")}
      >
        {status === STATUS.ERROR ? (
          <OperationState kind="failed" detail={failure}>
            {t("reports:message.failed")}
          </OperationState>
        ) : status === STATUS.CANCELLED ? (
          <OperationState kind="cancelled">
            {t("reports:message.cancelled")}
          </OperationState>
        ) : running ? (
          <OperationState kind="running">
            <LoadingText>{t("reports:message.computing")}</LoadingText>
          </OperationState>
        ) : pending ? (
          <OperationState kind="loading">
            <LoadingText>{t("common:loading")}</LoadingText>
          </OperationState>
        ) : shown.length === 0 ? (
          <OperationState kind="empty">
            {t("reports:message.noData")}
          </OperationState>
        ) : (
          <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
            <ArtifactList
              items={shown}
              ctx={{
                onSaveOverride: handleSaveOverride,
                onResetOverride: handleResetOverride,
              }}
              expanded={expanded}
              onExpandedChange={setExpanded}
              expandTitle={title}
            />
            {notes.map((note, index) => (
              <Callout
                key={`note-${index}`}
                tone={theme.palette.warning.main}
                Icon={WarningAmberRoundedIcon}
                title={t("reports:label.partitionsNotShown")}
                action={
                  <OperationAction
                    label={t("reports:button.downloadPartitionsNotShown")}
                    onClick={() => downloadArtifact(note)}
                  >
                    <DownloadRoundedIcon />
                  </OperationAction>
                }
              >
                <Typography
                  variant="subtitle2"
                  sx={{
                    mt: 1,
                    lineHeight: 1.55,
                    color: "text.secondary",
                    whiteSpace: "pre-line",
                    overflowWrap: "anywhere",
                  }}
                >
                  {localizePartitionLines(String(note.payload ?? ""), t)}
                </Typography>
              </Callout>
            ))}
          </Box>
        )}
      </OperationCard>

      <DeleteConfirmationModal
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        onConfirm={() => {
          setConfirmOpen(false);
          onDelete(report);
        }}
        content={t("reports:message.confirmDelete")}
      />
    </>
  );
}
