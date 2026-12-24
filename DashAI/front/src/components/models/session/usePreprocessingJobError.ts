import { useEffect, useState } from "react";
import { getJobDetails } from "../../../api/job";

interface JobDetails {
  entity_type?: string;
  entity_id?: number;
  error?: string | null;
}

export default function usePreprocessingJobError(
  sessionId: number | undefined,
  jobId: unknown,
  failed: boolean,
): string | null {
  const [error, setError] = useState<string | null>(null);
  const id = typeof jobId === "string" ? jobId : null;

  useEffect(() => {
    setError(null);
    if (!failed || !id || sessionId == null) return undefined;
    let active = true;
    (getJobDetails(id) as Promise<JobDetails>)
      .then((details) => {
        if (
          active &&
          details?.entity_type === "model_session" &&
          details.entity_id === sessionId
        ) {
          setError(details.error?.trim() || null);
        }
      })
      .catch(() => {
        if (active) setError(null);
      });
    return () => {
      active = false;
    };
  }, [failed, id, sessionId]);

  return error;
}
