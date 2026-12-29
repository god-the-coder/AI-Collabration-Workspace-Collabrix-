export function FormField({
  label,
  htmlFor,
  required = false,
  hint,
  error,
  children,
  className = "",
}) {
  return (
    <div className={className}>
      {label && (
        <label
          htmlFor={htmlFor}
          className="mb-1.5 block text-[12.5px] font-medium text-zinc-700 dark:text-zinc-300"
        >
          {label}
          {required && <span className="ml-0.5 text-red-500">*</span>}
        </label>
      )}
      {children}
      {error ? (
        <p role="alert" className="mt-1 text-[12px] font-medium text-red-500 dark:text-red-400">
          {error}
        </p>
      ) : hint ? (
        <p className="mt-1 text-[12px] text-zinc-500 dark:text-zinc-400">{hint}</p>
      ) : null}
    </div>
  );
}

const baseInputCls =
  "w-full rounded-xl border bg-white px-3.5 py-2 text-[13.5px] text-zinc-900 placeholder:text-zinc-400 transition-colors focus:outline-none focus:ring-2 disabled:cursor-not-allowed disabled:opacity-60 dark:bg-white/[0.04] dark:text-zinc-100 dark:placeholder:text-zinc-500";

export function TextInput({ error, className = "", ...props }) {
  const stateCls = error
    ? "border-red-400 focus:border-red-500 focus:ring-red-500/20 dark:border-red-500/60"
    : "border-zinc-200 focus:border-indigo-500/60 focus:ring-indigo-500/25 dark:border-white/[0.09] dark:focus:border-indigo-400/60";

  return <input className={`${baseInputCls} ${stateCls} ${className}`} {...props} />;
}

export function TextArea({ error, className = "", ...props }) {
  const stateCls = error
    ? "border-red-400 focus:border-red-500 focus:ring-red-500/20 dark:border-red-500/60"
    : "border-zinc-200 focus:border-indigo-500/60 focus:ring-indigo-500/25 dark:border-white/[0.09] dark:focus:border-indigo-400/60";

  return <textarea className={`${baseInputCls} resize-y ${stateCls} ${className}`} {...props} />;
}

export function SaveStatusBadge({ status, errorMessage, onRetry }) {
  if (!status || status === "idle") return null;

  if (status === "saving") {
    return (
      <span className="inline-flex items-center gap-1.5 text-[11.5px] font-medium text-zinc-500 dark:text-zinc-400">
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-indigo-500" />
        Saving…
      </span>
    );
  }

  if (status === "saved") {
    return (
      <span className="inline-flex items-center gap-1.5 text-[11.5px] font-medium text-emerald-600 dark:text-emerald-400">
        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
        Saved
      </span>
    );
  }

  if (status === "conflict") {
    return (
      <span
        title={errorMessage || "Conflict detected"}
        className="inline-flex items-center gap-1.5 text-[11.5px] font-medium text-amber-600 dark:text-amber-400"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-amber-500" />
        Updated elsewhere
      </span>
    );
  }

  if (status === "error") {
    return (
      <span className="inline-flex items-center gap-2 text-[11.5px] font-medium text-red-600 dark:text-red-400">
        <span>{errorMessage || "Save failed"}</span>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="underline decoration-red-500/50 underline-offset-2 hover:text-red-700 dark:hover:text-red-300"
          >
            Retry
          </button>
        )}
      </span>
    );
  }

  return null;
}

export function DraftRestoreBanner({
  isStale = false,
  onRestore,
  onDiscard,
  label = "Unsaved local draft found.",
}) {
  return (
    <div
      className={`flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3.5 py-2 text-[12px] ${
        isStale
          ? "border-amber-200/80 bg-amber-50/70 text-amber-800 dark:border-amber-500/20 dark:bg-amber-500/[0.08] dark:text-amber-300"
          : "border-indigo-200/80 bg-indigo-50/70 text-indigo-800 dark:border-indigo-500/20 dark:bg-indigo-500/[0.08] dark:text-indigo-300"
      }`}
    >
      <span className="font-medium">
        {isStale
          ? "A local draft exists, but newer server changes were detected."
          : label}
      </span>
      <div className="flex items-center gap-2">
        {onRestore && (
          <button
            type="button"
            onClick={onRestore}
            className="rounded-lg bg-white px-2.5 py-1 text-[11.5px] font-semibold text-zinc-900 shadow-sm ring-1 ring-zinc-200 hover:bg-zinc-50 dark:bg-white/10 dark:text-zinc-100 dark:ring-white/10 dark:hover:bg-white/15"
          >
            {isStale ? "Restore anyway" : "Restore draft"}
          </button>
        )}
        {onDiscard && (
          <button
            type="button"
            onClick={onDiscard}
            className="rounded-lg px-2 py-1 text-[11.5px] font-medium opacity-80 hover:opacity-100"
          >
            Discard
          </button>
        )}
      </div>
    </div>
  );
}
