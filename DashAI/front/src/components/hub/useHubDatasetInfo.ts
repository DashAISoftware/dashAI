import { useEffect, useState } from "react";
import {
  getDatasetInfo,
  type DatasetEntry,
  type DatasetInfo,
} from "../../api/hub";

const MAX_REMEMBERED = 200;

const remembered = new Map<string, Promise<DatasetInfo>>();

export function loadHubDatasetInfo(
  sourceName: string,
  datasetId: string,
): Promise<DatasetInfo> {
  const key = `${sourceName}::${datasetId}`;
  const known = remembered.get(key);
  if (known) return known;
  const request = getDatasetInfo(sourceName, datasetId)
    .catch((): DatasetInfo => ({}))
    .then((info) => {
      if (!info.id) remembered.delete(key);
      return info;
    });
  remembered.set(key, request);
  if (remembered.size > MAX_REMEMBERED) {
    remembered.delete(remembered.keys().next().value as string);
  }
  return request;
}

export function withHubDatasetInfo(
  dataset: DatasetEntry,
  info: DatasetInfo | null,
): DatasetEntry {
  return {
    ...dataset,
    description: info?.description || dataset.description || "",
    tags: info?.tags?.length ? info.tags : (dataset.tags ?? []),
    size_bytes: info?.size_bytes ?? dataset.size_bytes,
    license: dataset.license || info?.license || null,
    version: dataset.version || info?.version || null,
  };
}

export default function useHubDatasetInfo(
  sourceName: string | undefined,
  dataset: DatasetEntry | null,
) {
  const [info, setInfo] = useState<DatasetInfo | null>(null);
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
    loadHubDatasetInfo(sourceName, dataset.id).then((value) => {
      if (!active) return;
      setInfo(value);
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [dataset?.id, sourceName]);

  return { info, loading };
}
