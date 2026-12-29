import { useCallback, useEffect, useRef, useState } from "react";
import toast from "react-hot-toast";
import { getJobStatus, retryJob as retryJobApi } from "../api/jobs.api";
import { extractApiError } from "../utils/apiError";

/**
 * Polls a background job (`GET /api/v1/jobs/:jobId/`) until it reaches
 * `succeeded` or `failed`, with toast feedback and safe cancellation.
 */
export function useBackgroundJob({
  pollIntervalMs = 1500,
  onSuccess,
  onError,
} = {}) {
  const [job, setJob] = useState(null);
  const [isPolling, setIsPolling] = useState(false);

  const timerRef = useRef(null);
  const abortRef = useRef(null);
  const toastIdRef = useRef(null);
  const pollOnceRef = useRef(null);

  const stopPolling = useCallback(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setIsPolling(false);
  }, []);

  useEffect(() => () => stopPolling(), [stopPolling]);

  const pollOnce = useCallback(
    async (jobId, labels = {}) => {
      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const res = await getJobStatus(jobId, controller.signal);
        const state = res.data;
        setJob(state);

        if (state.status === "succeeded") {
          if (toastIdRef.current) {
            toast.success(labels.success || "Background task completed.", {
              id: toastIdRef.current,
            });
            toastIdRef.current = null;
          }
          setIsPolling(false);
          onSuccess?.(state);
          return;
        }

        if (state.status === "failed") {
          const msg = state.error || labels.error || "Background task failed.";
          if (toastIdRef.current) {
            toast.error(msg, { id: toastIdRef.current });
            toastIdRef.current = null;
          }
          setIsPolling(false);
          onError?.(state);
          return;
        }

        timerRef.current = setTimeout(() => {
          pollOnceRef.current?.(jobId, labels);
        }, pollIntervalMs);
      } catch (err) {
        if (err?.name === "CanceledError" || err?.code === "ERR_CANCELED") {
          return;
        }
        const msg = extractApiError(err, "Unable to check background task status.");
        if (toastIdRef.current) {
          toast.error(msg, { id: toastIdRef.current });
          toastIdRef.current = null;
        }
        setIsPolling(false);
      }
    },
    [pollIntervalMs, onSuccess, onError],
  );

  useEffect(() => {
    pollOnceRef.current = pollOnce;
  }, [pollOnce]);

  const startPolling = useCallback(
    (jobId, labels = {}) => {
      if (!jobId) return;
      stopPolling();
      setIsPolling(true);
      toastIdRef.current = toast.loading(labels.pending || "Processing in background...");
      pollOnce(jobId, labels);
    },
    [stopPolling, pollOnce],
  );

  const retry = useCallback(
    async (labels = {}) => {
      if (!job?.task_id) return null;
      const res = await retryJobApi(job.task_id);
      const next = res.data;
      setJob(next);
      startPolling(next.task_id, labels);
      return next;
    },
    [job, startPolling],
  );

  return {
    job,
    status: job?.status || "idle",
    isPolling,
    startPolling,
    stopPolling,
    retry,
  };
}
