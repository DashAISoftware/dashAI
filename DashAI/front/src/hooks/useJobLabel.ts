import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import useComponentDisplayNames from "./useComponentDisplayNames";
import {
  parseJobName,
  type JobKind,
  type JobNameSource,
} from "../utils/jobLabel";

export function useJobKindLabels() {
  const { t } = useTranslation(["common"]);
  return useMemo<Record<JobKind, string>>(
    () => ({
      train: t("common:jobLabel.kind.train"),
      predict: t("common:jobLabel.kind.predict"),
      report: t("common:jobLabel.kind.report"),
      explain: t("common:jobLabel.kind.explain"),
      explore: t("common:jobLabel.kind.explore"),
      convert: t("common:jobLabel.kind.convert"),
      dataset: t("common:jobLabel.kind.dataset"),
      document: t("common:jobLabel.kind.document"),
      download: t("common:jobLabel.kind.download"),
      hubDownload: t("common:jobLabel.kind.hubDownload"),
      generate: t("common:jobLabel.kind.generate"),
      rag: t("common:jobLabel.kind.rag"),
      indexing: t("common:jobLabel.kind.indexing"),
      preprocessing: t("common:jobLabel.kind.preprocessing"),
      plugins: t("common:jobLabel.kind.plugins"),
      update: t("common:jobLabel.kind.update"),
    }),
    [t],
  );
}

export default function useJobLabel(
  jobs: (JobNameSource | null | undefined)[],
) {
  const { t } = useTranslation(["common"]);
  const displayName = useComponentDisplayNames(
    jobs.map((job) => (job ? parseJobName(job).component : null)),
  );

  const kinds = useJobKindLabels();

  return useCallback(
    (job: JobNameSource | null | undefined) => {
      if (!job) return "";
      const parts = parseJobName(job);
      if (!parts.kind)
        return parts.fallback ?? t("common:jobQueue.details.unnamedJob");
      const withSubject = (kind: string, subject: string | null) =>
        subject ? t("common:jobLabel.withSubject", { kind, subject }) : kind;
      if (parts.kind === "convert" && parts.component)
        return withSubject(displayName(parts.component), parts.subject);
      const kind = kinds[parts.kind];
      if (parts.run && parts.dataset)
        return withSubject(
          kind,
          t("common:jobLabel.runOnDataset", {
            run: parts.run,
            dataset: parts.dataset,
          }),
        );
      return withSubject(
        kind,
        parts.component ? displayName(parts.component) : parts.subject,
      );
    },
    [displayName, kinds, t],
  );
}
