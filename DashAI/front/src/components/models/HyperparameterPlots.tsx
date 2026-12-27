import { useCallback, useEffect, useState, type ComponentType } from "react";
import { Box } from "@mui/material";
import { enqueueSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import {
  deleteRunPlotOverride as deleteRunPlotOverrideJs,
  getRunPlots as getRunPlotsJs,
  saveRunPlotOverride as saveRunPlotOverrideJs,
} from "../../api/run";
import { patchArtifactPayload as patchArtifactPayloadJs } from "../../utils/artifactOverrides";
import ArtifactListView from "../shared/ArtifactList";
import { hasPlotlyArtifact, usePlotReady } from "../shared/LazyPlot";
import LoadingText from "../shared/LoadingText";
import OperationCard from "./runResults/OperationCard";
import OperationState from "./runResults/OperationState";

type Artifact = Record<string, unknown>;

const VIEW = "hyperparameter";

const getRunPlots = getRunPlotsJs as unknown as (
  runId: number,
  view: string,
) => Promise<Artifact[]>;
const saveRunPlotOverride = saveRunPlotOverrideJs as unknown as (
  runId: number,
  view: string,
  index: number,
  figure: unknown,
) => Promise<unknown>;
const deleteRunPlotOverride = deleteRunPlotOverrideJs as unknown as (
  runId: number,
  view: string,
  index: number,
) => Promise<unknown>;
const patchArtifactPayload = patchArtifactPayloadJs as unknown as (
  items: Artifact[],
  index: number,
  payload: string,
) => Artifact[];
const ArtifactList = ArtifactListView as unknown as ComponentType<{
  items: Artifact[];
  ctx?: Record<string, unknown>;
  expanded?: boolean;
  onExpandedChange?: (value: boolean) => void;
  expandTitle?: string;
}>;

interface HyperparameterPlotsProps {
  run: { id: number; status: number };
}

export default function HyperparameterPlots({ run }: HyperparameterPlotsProps) {
  const { t } = useTranslation(["models", "common"]);
  const [plots, setPlots] = useState<Artifact[]>([]);
  const [loading, setLoading] = useState(true);
  const [expandedIndex, setExpandedIndex] = useState<number | null>(null);
  const plotReady = usePlotReady(run.status === 3);

  const fetchPlots = useCallback(async () => {
    try {
      setPlots(await getRunPlots(run.id, VIEW));
    } catch (error) {
      setPlots([]);
      const status = (error as { response?: { status?: number } })?.response
        ?.status;
      if (status !== 404) {
        enqueueSnackbar(t("models:error.hyperparameterPlots"), {
          variant: "error",
        });
        console.error("Error loading hyperparameter plots:", error);
      }
    }
  }, [run.id, t]);

  useEffect(() => {
    if (run.status === 3) {
      setLoading(true);
      fetchPlots().finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, [run.id, run.status, fetchPlots]);

  const handleSaveOverride = async (index: number, figure: unknown) => {
    try {
      await saveRunPlotOverride(run.id, VIEW, index, figure);
      setPlots((prev) =>
        patchArtifactPayload(prev, index, JSON.stringify(figure)),
      );
    } catch (error) {
      console.error("Error saving hyperparameter plot override:", error);
    }
  };

  const handleResetOverride = async (index: number) => {
    try {
      await deleteRunPlotOverride(run.id, VIEW, index);
      await fetchPlots();
    } catch (error) {
      console.error("Error resetting hyperparameter plot override:", error);
    }
  };

  const message = (() => {
    if (loading) return null;
    if (run.status === 1 || run.status === 2) {
      return t("models:label.hyperparameterPlotsTraining");
    }
    if (run.status === 4)
      return t("models:label.runFailedNoHyperparameterPlots");
    if (run.status === 5)
      return t("models:label.runCancelledNoHyperparameterPlots");
    if (run.status === 0) {
      return t("models:label.runNotStartedNoHyperparameterPlots");
    }
    if (plots.length === 0)
      return t("models:label.noHyperparameterPlotsAvailable");
    return null;
  })();

  if (loading || (!plotReady && hasPlotlyArtifact(plots))) {
    return (
      <Box sx={{ mt: 2 }}>
        <OperationState kind="loading" minHeight={200}>
          <LoadingText>{t("common:loading")}</LoadingText>
        </OperationState>
      </Box>
    );
  }

  if (message) {
    const kind =
      run.status === 4
        ? "failed"
        : run.status === 5
          ? "cancelled"
          : run.status === 1 || run.status === 2
            ? "running"
            : "empty";
    return (
      <Box sx={{ mt: 2 }}>
        <OperationState kind={kind} minHeight={200} emptyMark>
          {message}
        </OperationState>
      </Box>
    );
  }

  return (
    <Box
      sx={{
        pt: 2,
        pb: 4,
        display: "flex",
        flexDirection: "column",
        gap: 3,
      }}
    >
      {plots.map((item, index) => {
        const title =
          typeof item.title === "string" && item.title
            ? item.title
            : t("common:chart");
        return (
          <OperationCard
            key={`${index}-${title}`}
            title={title}
            canExpand
            onExpand={() => setExpandedIndex(index)}
          >
            <ArtifactList
              items={[item]}
              ctx={{
                onSaveOverride: handleSaveOverride,
                onResetOverride: handleResetOverride,
              }}
              expanded={expandedIndex === index}
              onExpandedChange={(value) =>
                setExpandedIndex(value ? index : null)
              }
              expandTitle={title}
            />
          </OperationCard>
        );
      })}
    </Box>
  );
}
