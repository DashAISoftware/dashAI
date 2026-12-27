import { useEffect, useState } from "react";
import { getDatasetInfo, type DatasetEntry } from "../../api/hub";

export interface HubDatasetInfo {
  description?: string;
  tags?: string[];
  size_bytes?: number | null;
}

export default function useHubDatasetInfo(
  sourceName: string | undefined,
  dataset: DatasetEntry | null,
) {
  const [info, setInfo] = useState<HubDatasetInfo | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!dataset || !sourceName) {
      setInfo(null);
      setLoading(false);
      return undefined;
    }
    let active = true;
    setInfo(null);
    setLoading(true);
    getDatasetInfo(sourceName, dataset.id)
      .then((value) => {
        if (active) setInfo(value as HubDatasetInfo);
      })
      .catch(() => {
        if (active) setInfo({});
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [dataset?.id, sourceName]);

  return { info, loading };
}
