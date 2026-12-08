import { useState } from "react";
import { useTranslation } from "react-i18next";
import DeleteConfirmationModal from "../threeSectionLayout/DeleteConfirmationModal";
import ExplainersPlot, { type ExplainerCacheEntry } from "./ExplainersPlot";
import {
  deleteExplainer,
  deleteExplainerPlotOverride,
  saveExplainerPlotOverride,
} from "../../api/explainer";
import LoadingText from "../shared/LoadingText";
import OperationCard from "../models/runResults/OperationCard";
import OperationState from "../models/runResults/OperationState";

const RUNNING_STATUSES = [1, 2];

interface ExplainerRecord {
  id: number;
  run_id?: number;
  explainer_name: string;
  status: number;
  huey_id?: string | null;
  input_dataset_path?: string | null;
}

interface ExplainersCardProps {
  explainer: ExplainerRecord;
  scope: "global" | "local";
  onDelete?: () => void;
  displayName?: string | null;
  cacheEntry?: ExplainerCacheEntry | null;
  onCacheUpdate?: ((patch: ExplainerCacheEntry) => void) | null;
  isHighlighted?: boolean;
}

export default function ExplainersCard({
  explainer,
  scope,
  onDelete,
  displayName = null,
  cacheEntry = null,
  onCacheUpdate = null,
  isHighlighted = false,
}: ExplainersCardProps) {
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [ready, setReady] = useState(false);
  const { t } = useTranslation(["explainers", "common"]);
  const isRunning = RUNNING_STATUSES.includes(explainer.status);
  const title = displayName || explainer.explainer_name;

  const handleConfirmDelete = async () => {
    await deleteExplainer(scope, String(explainer.id));
    setOpen(false);
    if (onDelete) {
      onDelete();
    } else {
      window.location.reload();
    }
  };

  const handleSaveOverride = async (index: number, figure: unknown) => {
    await saveExplainerPlotOverride(scope, explainer.id, index, figure);
  };

  const handleResetOverride = async (index: number) => {
    await deleteExplainerPlotOverride(scope, explainer.id, index);
  };

  return (
    <>
      <OperationCard
        title={title}
        status={explainer.status}
        highlighted={isHighlighted}
        canExpand={ready}
        onExpand={() => setExpanded(true)}
        onDelete={() => setOpen(true)}
        deleteDisabled={isRunning}
      >
        {isRunning ? (
          <OperationState kind="running">
            <LoadingText>
              {t("explainers:label.explainerInProgress")}
            </LoadingText>
          </OperationState>
        ) : (
          <ExplainersPlot
            explainer={explainer}
            scope={scope}
            onSaveOverride={handleSaveOverride}
            onResetOverride={handleResetOverride}
            cacheEntry={cacheEntry}
            onCacheUpdate={onCacheUpdate}
            expanded={expanded}
            onExpandedChange={setExpanded}
            expandTitle={title}
            onReadyChange={setReady}
          />
        )}
      </OperationCard>

      <DeleteConfirmationModal
        open={open}
        onClose={() => setOpen(false)}
        onConfirm={handleConfirmDelete}
        content={t("explainers:label.deleteExplainerConfirmation")}
      />
    </>
  );
}
