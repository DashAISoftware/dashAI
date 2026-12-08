import React, { useCallback, useEffect, useState } from "react";
import PropTypes from "prop-types";
import { Box, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";

import {
  deleteReportPlotOverride,
  getReportArtifacts,
  saveReportPlotOverride,
} from "../../api/report";
import ArtifactList from "../shared/ArtifactList";
import LoadingText from "../shared/LoadingText";
import OperationCard from "../models/runResults/OperationCard";
import DeleteConfirmationModal from "../threeSectionLayout/DeleteConfirmationModal";
import { patchArtifactPayload } from "../../utils/artifactOverrides";

/** Status codes shared with the backend ReportStatus enum. */
const STATUS = {
  NOT_STARTED: 0,
  DELIVERED: 1,
  STARTED: 2,
  FINISHED: 3,
  ERROR: 4,
  CANCELLED: 5,
};

/**
 * One computed report: its name, its job status, and its artifacts. The
 * artifacts arrive as one selector entry per evaluation partition, so the
 * partition is chosen inside the card rather than at creation.
 */
export default function ReportCard({
  report,
  displayName,
  onDelete,
  isHighlighted = false,
}) {
  const { t } = useTranslation(["reports", "common"]);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [artifacts, setArtifacts] = useState([]);
  const [loading, setLoading] = useState(report.status === STATUS.FINISHED);
  const [status, setStatus] = useState(report.status);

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
  // No poll here on purpose. A running report has no artifacts to fetch yet,
  // and the parent already polls the list while any report is running, so a
  // second timer would only double the requests during the window the user is
  // waiting through. The status arriving from the parent is what flips this
  // card, and that triggers the fetch above.

  const handleSaveOverride = async (index, figure) => {
    try {
      await saveReportPlotOverride(report.id, index, figure);
      // Keep the fetched list in step with what was just persisted, so a
      // grouped selector switching entry and back still shows the edit.
      setArtifacts((prev) =>
        patchArtifactPayload(prev, index, JSON.stringify(figure)),
      );
    } catch (error) {
      console.error("Error saving report plot override:", error);
    }
  };

  const handleResetOverride = async (index) => {
    try {
      await deleteReportPlotOverride(report.id, index);
      await fetchArtifacts();
    } catch (error) {
      console.error("Error resetting report plot override:", error);
    }
  };

  const title = displayName || report.report_name;
  const ready = status === STATUS.FINISHED && !loading && artifacts.length > 0;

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
          <Typography sx={{ fontSize: 13, color: "error.main" }}>
            {t("reports:message.failed")}
          </Typography>
        ) : status === STATUS.CANCELLED ? (
          <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
            {t("reports:message.cancelled")}
          </Typography>
        ) : running || loading ? (
          <Box sx={{ py: 3, textAlign: "center" }}>
            <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
              <LoadingText>{t("reports:message.computing")}</LoadingText>
            </Typography>
          </Box>
        ) : artifacts.length === 0 ? (
          <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
            {t("reports:message.noData")}
          </Typography>
        ) : (
          <ArtifactList
            items={artifacts}
            ctx={{
              onSaveOverride: handleSaveOverride,
              onResetOverride: handleResetOverride,
            }}
            expanded={expanded}
            onExpandedChange={setExpanded}
            expandTitle={title}
          />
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

ReportCard.propTypes = {
  report: PropTypes.shape({
    id: PropTypes.number.isRequired,
    report_name: PropTypes.string,
    status: PropTypes.number,
  }).isRequired,
  displayName: PropTypes.string,
  onDelete: PropTypes.func.isRequired,
  isHighlighted: PropTypes.bool,
};
