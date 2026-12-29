import { useCallback, useEffect, useRef, useState } from "react";
import { clearDraft, writeDraft } from "../lib/formUtils";

/**
 * Manages debounced local draft persistence and optional debounced backend autosave
 * with explicit status tracking ('idle' | 'saving' | 'saved' | 'error' | 'conflict')
 * and safe retry/cancellation handling.
 */
export function useAutosaveDraft({
  draftKey,
  values,
  isDirty = false,
  enabled = true,
  serverUpdatedAt = null,
  onAutosave,
  debounceMs = 1500,
  localDebounceMs = 300,
}) {
  const [status, setStatus] = useState("idle");
  const [errorMessage, setErrorMessage] = useState(null);
  const [lastSavedAt, setLastSavedAt] = useState(null);

  const inFlightRef = useRef(false);
  const latestValuesRef = useRef(values);
  const latestEnabledRef = useRef(enabled);
  const latestDirtyRef = useRef(isDirty);
  const latestOnAutosaveRef = useRef(onAutosave);
  const seqRef = useRef(0);

  useEffect(() => {
    latestValuesRef.current = values;
    latestEnabledRef.current = enabled;
    latestDirtyRef.current = isDirty;
    latestOnAutosaveRef.current = onAutosave;
  }, [values, enabled, isDirty, onAutosave]);

  // Debounced localStorage persistence while dirty
  useEffect(() => {
    if (!enabled || !draftKey) return undefined;
    if (!isDirty) return undefined;

    const timer = setTimeout(() => {
      writeDraft(draftKey, latestValuesRef.current, { serverUpdatedAt });
    }, localDebounceMs);

    return () => clearTimeout(timer);
  }, [draftKey, values, isDirty, enabled, serverUpdatedAt, localDebounceMs]);

  const executeAutosave = useCallback(async () => {
    const saveFn = latestOnAutosaveRef.current;
    if (!saveFn || !latestEnabledRef.current || !latestDirtyRef.current) return;
    if (inFlightRef.current) return;

    const callSeq = ++seqRef.current;
    inFlightRef.current = true;
    setStatus("saving");
    setErrorMessage(null);

    try {
      await saveFn(latestValuesRef.current);
      if (callSeq !== seqRef.current) return;
      setStatus("saved");
      setLastSavedAt(Date.now());
      if (draftKey) clearDraft(draftKey);
    } catch (err) {
      if (callSeq !== seqRef.current) return;
      const httpStatus = err?.response?.status;
      if (httpStatus === 409 || httpStatus === 412) {
        setStatus("conflict");
        setErrorMessage(
          "This item was modified elsewhere. Refresh before saving to avoid overwriting newer changes.",
        );
      } else {
        setStatus("error");
        setErrorMessage(
          err?.response?.data?.detail ||
            err?.response?.data?.message ||
            "Autosave failed. Your draft is saved locally.",
        );
      }
    } finally {
      inFlightRef.current = false;
    }
  }, [draftKey]);

  // Debounced backend autosave when onAutosave is provided
  useEffect(() => {
    if (!onAutosave || !enabled || !isDirty) return undefined;

    const timer = setTimeout(() => {
      executeAutosave();
    }, debounceMs);

    return () => clearTimeout(timer);
  }, [onAutosave, enabled, isDirty, values, debounceMs, executeAutosave]);

  const resetStatus = useCallback(() => {
    seqRef.current += 1;
    setStatus("idle");
    setErrorMessage(null);
  }, []);

  const discardDraft = useCallback(() => {
    if (draftKey) clearDraft(draftKey);
    resetStatus();
  }, [draftKey, resetStatus]);

  return {
    status,
    errorMessage,
    lastSavedAt,
    retry: executeAutosave,
    resetStatus,
    discardDraft,
  };
}
