import { useEffect, useState } from "react";
import { getJobStatus } from "../../../api/job";

export default function useJobError(
  hueyId: unknown,
  failed: boolean,
): string | null {
  const [error, setError] = useState<string | null>(null);
  const id = typeof hueyId === "string" ? hueyId : null;

  useEffect(() => {
    setError(null);
    if (!failed || !id) return undefined;
    let active = true;
    getJobStatus(id)
      .then((job: { error?: string | null }) => {
        if (active) setError(job?.error?.trim() || null);
      })
      .catch(() => {
        if (active) setError(null);
      });
    return () => {
      active = false;
    };
  }, [failed, id]);

  return error;
}
