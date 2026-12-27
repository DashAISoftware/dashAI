import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { getComponents } from "../../api/component";
import { getApiDetail } from "../../utils/apiError";
import type { PickableComponent } from "../../components/custom/componentTypes";

interface DatasetSourcesState {
  sources: PickableComponent[];
  loading: boolean;
  error: string | null;
  reload: () => void;
  labelOf: (name?: string | null) => string;
}

export default function useDatasetSources(enabled = true): DatasetSourcesState {
  const { i18n } = useTranslation();
  const [sources, setSources] = useState<PickableComponent[]>([]);
  const [loading, setLoading] = useState(enabled);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!enabled) return undefined;
    let active = true;
    setLoading(true);
    setError(null);
    getComponents({ selectTypes: ["DatasetSource"] })
      .then((list) => {
        if (active) setSources(list as unknown as PickableComponent[]);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setSources([]);
        setError(getApiDetail(err, "") as string);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [enabled, i18n.language, attempt]);

  const reload = useCallback(() => setAttempt((value) => value + 1), []);

  const labelOf = useCallback(
    (name?: string | null) => {
      if (!name) return "";
      const source = sources.find((item) => item.name === name);
      return source?.display_name || source?.name || name;
    },
    [sources],
  );

  return { sources, loading, error, reload, labelOf };
}
