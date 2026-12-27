import { useState, useCallback, useEffect, useRef } from "react";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import { listDatafiles, deleteDatafile } from "../../api/hub";
import { deleteJob } from "../../api/job";
import { subscribeJobs, TERMINAL_JOB_STATUSES } from "../../utils/jobPoller";

export function useDownloads() {
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["hub"]);
  const [downloads, setDownloads] = useState([]);
  const cancelledIdsRef = useRef(new Set());

  const withCancelled = useCallback((download) => {
    if (download.status === "downloading") {
      cancelledIdsRef.current.delete(download.id);
      return download;
    }
    if (download.status === "error" && cancelledIdsRef.current.has(download.id))
      return { ...download, status: "cancelled", error_message: null };
    return download;
  }, []);

  const fetchDownloads = useCallback(async () => {
    const data = (await listDatafiles()).map(withCancelled);
    setDownloads((prev) =>
      data.map((row) => {
        const known = prev.find((item) => item.id === row.id);
        return known?.job_id && row.status === "downloading"
          ? { ...row, job_id: known.job_id }
          : row;
      }),
    );
    return data;
  }, [withCancelled]);

  useEffect(() => {
    fetchDownloads().catch(() => {});
  }, [fetchDownloads]);

  useEffect(() => {
    const unsubscribe = subscribeJobs((jobs) => {
      if (
        Array.isArray(jobs) &&
        jobs.some(
          (j) =>
            j.task_type === "DatafileJob" &&
            TERMINAL_JOB_STATUSES.includes(j.status),
        )
      ) {
        fetchDownloads().catch(() => {});
      }
    });
    return unsubscribe;
  }, [fetchDownloads]);

  const deleteDownloadById = useCallback(
    async (id) => {
      const name = downloads.find((d) => d.id === id)?.name ?? "";
      try {
        await deleteDatafile(id);
        setDownloads((prev) => prev.filter((d) => d.id !== id));
        enqueueSnackbar(t("hub:deleteSuccess", { name }), {
          variant: "success",
        });
        return true;
      } catch {
        enqueueSnackbar(t("hub:deleteError"), { variant: "error" });
        return false;
      }
    },
    [downloads, enqueueSnackbar, t],
  );

  const updateDownload = useCallback(
    (updated) => {
      const next = withCancelled(updated);
      setDownloads((prev) => prev.map((d) => (d.id === next.id ? next : d)));
    },
    [withCancelled],
  );

  const addDownload = useCallback(
    (dl) => {
      const next = withCancelled(dl);
      setDownloads((prev) =>
        prev.some((d) => d.id === next.id)
          ? prev.map((d) => (d.id === next.id ? next : d))
          : [...prev, next],
      );
    },
    [withCancelled],
  );

  const cancelDownload = useCallback(
    async (download) => {
      if (!download?.job_id) return false;
      cancelledIdsRef.current.add(download.id);
      try {
        await deleteJob(download.job_id);
        return true;
      } catch {
        cancelledIdsRef.current.delete(download.id);
        enqueueSnackbar(t("hub:cancelDownloadError"), { variant: "error" });
        return false;
      }
    },
    [enqueueSnackbar, t],
  );

  return {
    downloads,
    fetchDownloads,
    deleteDownloadById,
    updateDownload,
    addDownload,
    cancelDownload,
  };
}
