import { useEffect, useState } from "react";
import { getJobDetails, getJobs } from "../../api/job";
import { subscribeJobs, TERMINAL_JOB_STATUSES } from "../../utils/jobPoller";

const MAX_LOOKUPS = 10;

interface JobRecord {
  id: string;
  task_type?: string;
  job_name?: string;
  status?: string;
  progress?: number | null;
  progress_message?: string | null;
}

interface JobDetails {
  entity_type?: string;
  entity_id?: number;
}

export interface DocumentJobProgress {
  progress: number | null;
  message: string | null;
}

async function findDocumentJob(
  documentId: number,
  name: string | null,
): Promise<JobRecord | null> {
  const jobs = (await getJobs()) as unknown as JobRecord[];
  const open = (Array.isArray(jobs) ? jobs : []).filter(
    (job) =>
      job.task_type === "DocumentJob" &&
      !TERMINAL_JOB_STATUSES.includes(job.status ?? ""),
  );
  const label = name ? `Document: ${name}` : null;
  const ordered = [
    ...open.filter((job) => job.job_name === label),
    ...open.filter((job) => job.job_name !== label),
  ].slice(0, MAX_LOOKUPS);
  for (const job of ordered) {
    const details = (await getJobDetails(job.id)) as unknown as JobDetails;
    if (
      details?.entity_type === "document" &&
      details.entity_id === documentId
    ) {
      return job;
    }
  }
  return null;
}

const toProgress = (job: JobRecord): DocumentJobProgress => ({
  progress: typeof job.progress === "number" ? job.progress : null,
  message: job.progress_message?.trim() || null,
});

export default function useDocumentJobProgress(
  documentId: number | null | undefined,
  name: string | null | undefined,
  processing: boolean,
): DocumentJobProgress | null {
  const [jobId, setJobId] = useState<string | null>(null);
  const [state, setState] = useState<DocumentJobProgress | null>(null);

  useEffect(() => {
    setJobId(null);
    setState(null);
    if (!processing || documentId == null) return undefined;
    let active = true;
    findDocumentJob(documentId, name ?? null)
      .then((job) => {
        if (!active || !job) return;
        setJobId(job.id);
        setState(toProgress(job));
      })
      .catch((lookupError) => {
        console.error("Failed to find the document job:", lookupError);
      });
    return () => {
      active = false;
    };
  }, [documentId, name, processing]);

  useEffect(() => {
    if (!jobId) return undefined;
    return subscribeJobs((jobs: JobRecord[]) => {
      const job = Array.isArray(jobs)
        ? jobs.find((item) => item.id === jobId)
        : undefined;
      if (job) setState(toProgress(job));
    });
  }, [jobId]);

  return state;
}
