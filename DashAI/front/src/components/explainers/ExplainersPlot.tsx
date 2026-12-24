import {
  useEffect,
  useMemo,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";

import { getExplainerPlot as getExplainerPlotRequest } from "../../api/explainer";
import type { ITableSource } from "../../api/datasets";
import ArtifactListView from "../shared/ArtifactList";
import { hasPlotlyArtifact, usePlotReady } from "../shared/LazyPlot";
import { patchArtifactPayload } from "../../utils/artifactOverrides";
import ExplainerInstanceTableView from "./ExplainerInstanceTable";
import StoryBox from "./StoryBox";
import LoadingText from "../shared/LoadingText";
import OperationState from "../models/runResults/OperationState";
import useJobError from "../models/runResults/useJobError";

export type ExplainerArtifact = Record<string, unknown> & {
  type?: string;
  title?: string | null;
  story?: Record<string, string>;
};

export interface ExplainerCacheEntry {
  items?: ExplainerArtifact[] | null;
  selectedGroups?: Record<number, number>;
}

interface SelectorProps {
  titles: string[];
  selectedIndex?: number;
  onSelect: (index: number) => void;
}

interface ExplainersPlotProps {
  explainer: {
    id: number;
    status: number;
    huey_id?: string | null;
    input_dataset_path?: string | null;
  };
  scope: "global" | "local";
  onSaveOverride?: ((index: number, figure: unknown) => Promise<void>) | null;
  onResetOverride?: ((index: number) => Promise<void>) | null;
  cacheEntry?: ExplainerCacheEntry | null;
  onCacheUpdate?: ((patch: ExplainerCacheEntry) => void) | null;
  expanded?: boolean | null;
  onExpandedChange?: ((value: boolean) => void) | null;
  expandTitle?: ReactNode;
  onReadyChange?: ((ready: boolean) => void) | null;
}

const ArtifactList = ArtifactListView as unknown as ComponentType<{
  items: ExplainerArtifact[];
  ctx: {
    onSaveOverride: ((index: number, figure: unknown) => Promise<void>) | null;
    onResetOverride: ((index: number) => Promise<void>) | null;
  };
  renderGroupSelector: (props: SelectorProps) => ReactNode;
  wideSelector: boolean;
  expanded: boolean | null;
  onExpandedChange: ((value: boolean) => void) | null;
  expandTitle: ReactNode;
  renderStory: (entry: ExplainerArtifact) => ReactNode;
  fallbackGroupTitle: (index: number) => string;
  selection: {
    selectedFor: (index: number) => number;
    onSelect: (index: number, value: number) => void;
  } | null;
}>;

const ExplainerInstanceTable =
  ExplainerInstanceTableView as unknown as ComponentType<
    SelectorProps & { tableSource: ITableSource | null }
  >;

function parseExplanationArtifacts(items: unknown[]): ExplainerArtifact[] {
  return items.map((item) =>
    typeof item === "string"
      ? { type: "plotly", payload: item, title: null, role: "explanation" }
      : (item as ExplainerArtifact),
  );
}

export default function ExplainersPlot({
  explainer,
  scope,
  onSaveOverride = null,
  onResetOverride = null,
  cacheEntry = null,
  onCacheUpdate = null,
  expanded = null,
  onExpandedChange = null,
  expandTitle = null,
  onReadyChange = null,
}: ExplainersPlotProps) {
  const { enqueueSnackbar } = useSnackbar();
  const cachedItems = cacheEntry ? cacheEntry.items : null;
  const [items, setItems] = useState<ExplainerArtifact[]>(
    () => cachedItems ?? [],
  );
  const [loading, setLoading] = useState(() => cachedItems == null);
  const { t } = useTranslation(["explainers", "common"]);
  const failure = useJobError(explainer.huey_id, explainer.status === 4);
  const isLocal = scope === "local";
  const hasInputRows = isLocal && Boolean(explainer.input_dataset_path);
  const tableSource = useMemo<ITableSource | null>(
    () => (hasInputRows ? { source: "explainer", id: explainer.id } : null),
    [hasInputRows, explainer.id],
  );

  const getExplainerPlot = async () => {
    setLoading(true);
    try {
      const response = await getExplainerPlotRequest(
        String(explainer.id),
        scope,
      );
      if (!response || response.length === 0) {
        setItems([]);
        if (onCacheUpdate) onCacheUpdate({ items: [] });
        enqueueSnackbar(t("explainers:error.noData"), { variant: "warning" });
      } else {
        const parsed = parseExplanationArtifacts(response);
        setItems(parsed);
        if (onCacheUpdate) onCacheUpdate({ items: parsed });
      }
    } catch (error) {
      setItems([]);
      if (onCacheUpdate) onCacheUpdate({ items: [] });
      enqueueSnackbar(t("explainers:error.fetchExplainers"), {
        variant: "error",
      });
      console.error(error);
    } finally {
      setLoading(false);
    }
  };

  const plotReady = usePlotReady(explainer.status === 3);
  const pending = loading || (!plotReady && hasPlotlyArtifact(items));
  const ready = !pending && explainer.status === 3 && items.length > 0;
  useEffect(() => {
    if (onReadyChange) onReadyChange(ready);
  }, [ready, onReadyChange]);

  useEffect(() => {
    if (explainer.status !== 3) return;
    if (cacheEntry && cacheEntry.items != null) {
      setItems(cacheEntry.items);
      setLoading(false);
      return;
    }
    getExplainerPlot();
  }, [explainer.id, explainer.status, scope]);

  if (pending || explainer.status !== 3) {
    if (explainer.status === 4) {
      return (
        <OperationState kind="failed" detail={failure}>
          {t("explainers:error.explainerFailed")}
        </OperationState>
      );
    }
    if (explainer.status === 5) {
      return (
        <OperationState kind="cancelled">
          {t("explainers:message.explainerCancelled")}
        </OperationState>
      );
    }
    if (explainer.status === 1 || explainer.status === 2) {
      return (
        <OperationState kind="running">
          <LoadingText>{t("explainers:label.explainerInProgress")}</LoadingText>
        </OperationState>
      );
    }
    return (
      <OperationState kind="loading">
        <LoadingText>{t("common:loading")}</LoadingText>
      </OperationState>
    );
  }

  if (items.length === 0) {
    return (
      <OperationState kind="empty">
        {t("explainers:error.noData")}
      </OperationState>
    );
  }

  const handleSaveOverride = onSaveOverride
    ? async (index: number, figure: unknown) => {
        await onSaveOverride(index, figure);
        const patched = patchArtifactPayload(
          items,
          index,
          JSON.stringify(figure),
        );
        setItems(patched);
        if (onCacheUpdate) onCacheUpdate({ items: patched });
      }
    : null;

  const handleResetOverride = onResetOverride
    ? async (index: number) => {
        await onResetOverride(index);
        await getExplainerPlot();
      }
    : null;

  return (
    <ArtifactList
      items={items}
      ctx={{
        onSaveOverride: handleSaveOverride,
        onResetOverride: handleResetOverride,
      }}
      renderGroupSelector={(selectorProps: SelectorProps) => (
        <ExplainerInstanceTable tableSource={tableSource} {...selectorProps} />
      )}
      wideSelector={Boolean(tableSource)}
      expanded={expanded}
      onExpandedChange={onExpandedChange}
      expandTitle={expandTitle}
      renderStory={(entry: ExplainerArtifact) => (
        <StoryBox story={entry.story} groupTitle={entry.title ?? null} />
      )}
      fallbackGroupTitle={(index: number) =>
        t("explainers:label.instanceNumber", { number: index + 1 })
      }
      selection={
        onCacheUpdate
          ? {
              selectedFor: (index: number) =>
                cacheEntry?.selectedGroups?.[index] ?? 0,
              onSelect: (index: number, value: number) =>
                onCacheUpdate({
                  selectedGroups: {
                    ...(cacheEntry?.selectedGroups ?? {}),
                    [index]: value,
                  },
                }),
            }
          : null
      }
    />
  );
}
