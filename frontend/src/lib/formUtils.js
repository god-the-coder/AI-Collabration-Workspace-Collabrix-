const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const SLUG_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

export function validateRequired(value, label = "This field") {
  if (value === null || value === undefined) return `${label} is required.`;
  if (typeof value === "string" && !value.trim()) {
    return `${label} is required.`;
  }
  return null;
}

export function validateMinLength(value, min, label = "This field") {
  const str = typeof value === "string" ? value.trim() : String(value ?? "");
  if (str.length > 0 && str.length < min) {
    return `${label} must be at least ${min} characters.`;
  }
  return null;
}

export function validateMaxLength(value, max, label = "This field") {
  const str = typeof value === "string" ? value : String(value ?? "");
  if (str.length > max) {
    return `${label} must be at most ${max} characters.`;
  }
  return null;
}

export function validateEmail(value, label = "Email") {
  const str = typeof value === "string" ? value.trim() : "";
  if (!str) return `${label} is required.`;
  if (!EMAIL_RE.test(str)) return "Please enter a valid email address.";
  return null;
}

export function validateSlug(value, label = "Workspace URL") {
  const str = typeof value === "string" ? value.trim() : "";
  if (!str) return `${label} is required.`;
  if (str.length < 2 || str.length > 60 || !SLUG_RE.test(str)) {
    return `${label} may only contain lowercase letters, numbers, and hyphens.`;
  }
  return null;
}

export function runValidators(values, schema) {
  const errors = {};
  for (const [field, rules] of Object.entries(schema || {})) {
    const val = values?.[field];
    const ruleList = Array.isArray(rules) ? rules : [rules];
    for (const rule of ruleList) {
      if (typeof rule !== "function") continue;
      const err = rule(val, values);
      if (err) {
        errors[field] = err;
        break;
      }
    }
  }
  return {
    isValid: Object.keys(errors).length === 0,
    errors,
  };
}

export function extractFieldErrors(
  err,
  fallback = "Something went wrong. Please try again.",
) {
  const data = err?.response?.data ?? err;
  const fieldErrors = {};

  const errorBag =
    data?.errors && typeof data.errors === "object" && !Array.isArray(data.errors)
      ? data.errors
      : data && typeof data === "object" && !Array.isArray(data)
        ? data
        : null;

  if (errorBag) {
    for (const [key, val] of Object.entries(errorBag)) {
      if (key === "detail" || key === "message" || key === "code" || key === "non_field_errors") {
        continue;
      }
      if (Array.isArray(val) && typeof val[0] === "string") {
        fieldErrors[key] = val[0];
      } else if (typeof val === "string") {
        fieldErrors[key] = val;
      }
    }
  }

  let formError = fallback;
  if (typeof data?.errors === "string") {
    formError = data.errors;
  } else if (Array.isArray(data?.errors) && data.errors[0]) {
    formError = data.errors[0];
  } else if (Array.isArray(data?.non_field_errors) && data.non_field_errors[0]) {
    formError = data.non_field_errors[0];
  } else if (typeof data?.detail === "string") {
    formError = data.detail;
  } else if (typeof data?.message === "string") {
    formError = data.message;
  } else {
    const firstFieldErr = Object.values(fieldErrors)[0];
    if (firstFieldErr) formError = firstFieldErr;
  }

  return { fieldErrors, formError };
}

function getSafeStorage(storage) {
  if (storage) return storage;
  try {
    return typeof window !== "undefined" ? window.localStorage : null;
  } catch {
    return null;
  }
}

export function readDraft(key, storage) {
  const store = getSafeStorage(storage);
  if (!key || !store) return null;
  try {
    const raw = store.getItem(key);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || !("data" in parsed)) {
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

export function writeDraft(key, data, meta = {}, storage) {
  const store = getSafeStorage(storage);
  if (!key || !store) return false;
  try {
    const payload = {
      data,
      savedAt: meta.savedAt || Date.now(),
      serverUpdatedAt: meta.serverUpdatedAt || null,
    };
    store.setItem(key, JSON.stringify(payload));
    return true;
  } catch {
    return false;
  }
}

export function clearDraft(key, storage) {
  const store = getSafeStorage(storage);
  if (!key || !store) return;
  try {
    store.removeItem(key);
  } catch {
    // Ignore storage access errors in restricted environments
  }
}

export function isDraftStale(draft, serverUpdatedAt) {
  if (!draft || !serverUpdatedAt) return false;
  const serverMs = Date.parse(serverUpdatedAt);
  if (Number.isNaN(serverMs)) return false;

  if (draft.serverUpdatedAt) {
    const draftServerMs = Date.parse(draft.serverUpdatedAt);
    if (!Number.isNaN(draftServerMs)) {
      return serverMs > draftServerMs;
    }
  }
  return typeof draft.savedAt === "number" ? serverMs > draft.savedAt : false;
}

export function isDraftDifferent(draftData, baselineData, fields) {
  if (!draftData || typeof draftData !== "object") return false;
  const keys = Array.isArray(fields) ? fields : Object.keys(draftData);
  return keys.some((k) => (draftData[k] ?? "") !== (baselineData?.[k] ?? ""));
}
