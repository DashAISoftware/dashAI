import { useCallback, useMemo } from "react";
import { useModels } from "./ModelsContext";
import {
  componentLabels,
  type NamedComponent,
} from "../../utils/componentLabel";

export default function useMetricLabel() {
  const context = useModels() as { allMetrics?: NamedComponent[] } | null;
  const metrics = context?.allMetrics;
  const labels = useMemo(() => componentLabels(metrics), [metrics]);
  return useCallback((name: string) => labels[name] ?? name, [labels]);
}
