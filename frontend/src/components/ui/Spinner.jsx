import { cn } from "../../lib/designTokens";
import Button from "./Button";

const SIZES = {
  sm: "h-4 w-4 border-2",
  md: "h-6 w-6 border-2",
  lg: "h-8 w-8 border-[2.5px]",
};

export function Spinner({ size = "md", className = "", label = "Loading..." }) {
  return (
    <span
      role="status"
      aria-label={label}
      className={cn(
        "inline-block animate-spin rounded-full border-indigo-500 border-t-transparent",
        SIZES[size] || SIZES.md,
        className,
      )}
    />
  );
}

export function ErrorState({
  message = "Something went wrong.",
  onRetry,
  className = "",
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-2xl border border-red-200/70 bg-red-50/40 px-4 py-12 text-center dark:border-red-500/15 dark:bg-red-500/[0.04]",
        className,
      )}
    >
      <p className="text-[13.5px] font-medium text-red-600 dark:text-red-400">
        {message}
      </p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}

export function EmptyState({
  title = "Nothing here yet",
  description,
  action,
  className = "",
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-2 rounded-2xl border border-dashed border-zinc-200/80 px-4 py-14 text-center dark:border-white/[0.08]",
        className,
      )}
    >
      <p className="text-[14px] font-semibold text-zinc-800 dark:text-zinc-200">
        {title}
      </p>
      {description && (
        <p className="max-w-sm text-[12.5px] text-zinc-500 dark:text-zinc-400">
          {description}
        </p>
      )}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export default Spinner;
