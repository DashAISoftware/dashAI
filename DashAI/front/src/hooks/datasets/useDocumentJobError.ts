import { useEffect, useState } from "react";
import { getJobDetails, getJobs } from "../../api/job";
import redactPaths from "../../utils/redactPaths";

const MAX_LOOKUPS = 20;

interface JobRecord {
  id: string;
  task_type?: string;
  job_name?: string;
  status?: string;
}

interface JobDetails {
  entity_type?: string;
  entity_id?: number;
  error?: string | null;
}

const cache = new Map<string, string | null>();

async function findDocumentJobError(
  documentId: number,
  name: string | null,
): Promise<string | null> {
  const jobs = (await getJobs()) as unknown as JobRecord[];
  const failed = (Array.isArray(jobs) ? jobs : []).filter(
    (job) => job.task_type === "DocumentJob" && job.status === "error",
  );
  const label = name ? `Document: ${name}` : null;
  const ordered = [
    ...failed.filter((job) => job.job_name === label),
    ...failed.filter((job) => job.job_name !== label),
  ].slice(0, MAX_LOOKUPS);
  for (const job of ordered) {
    const details = (await getJobDetails(job.id)) as unknown as JobDetails;
    if (
      details?.entity_type === "document" &&
      details.entity_id === documentId
    ) {
      const text = details.error?.trim();
      return text ? redactPaths(text) : null;
    }
  }
  return null;
}

export default function useDocumentJobError(
  documentId: number | null | undefined,
  name: string | null | undefined,
  created: string | null | undefined,
  failed: boolean,
): string | null {
  const cacheKey = documentId != null ? `${documentId}:${created ?? ""}` : null;
  const [error, setError] = useState<string | null>(() =>
    failed && cacheKey != null ? (cache.get(cacheKey) ?? null) : null,
  );

  useEffect(() => {
    if (!failed || documentId == null || cacheKey == null) {
      setError(null);
      return undefined;
    }
    if (cache.has(cacheKey)) {
      setError(cache.get(cacheKey) ?? null);
      return undefined;
    }
    let active = true;
    setError(null);
    findDocumentJobError(documentId, name ?? null)
      .then((found) => {
        cache.set(cacheKey, found);
        if (active) setError(found);
      })
      .catch((lookupError) => {
        console.error("Failed to fetch the document job error:", lookupError);
      });
    return () => {
      active = false;
    };
  }, [cacheKey, documentId, name, failed]);

  return error;
}
