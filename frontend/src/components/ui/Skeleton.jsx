import clsx from "clsx";

export function Skeleton({ className, ...props }) {
  return (
    <div
      className={clsx(
        "animate-pulse rounded-lg bg-zinc-200/80 dark:bg-white/[0.07]",
        className,
      )}
      {...props}
    />
  );
}

export function SkeletonText({ lines = 3, className }) {
  return (
    <div className={clsx("space-y-2", className)}>
      {Array.from({ length: lines }).map((_, idx) => (
        <Skeleton
          key={idx}
          className={clsx(
            "h-3",
            idx === lines - 1 ? "w-2/3" : "w-full",
          )}
        />
      ))}
    </div>
  );
}

export function SkeletonCardList({ count = 3, heightClass = "h-20", className }) {
  return (
    <div className={clsx("space-y-3", className)}>
      {Array.from({ length: count }).map((_, idx) => (
        <div
          key={idx}
          className={clsx(
            "rounded-2xl border border-zinc-200/70 bg-white/70 p-4 dark:border-white/[0.06] dark:bg-white/[0.025]",
            heightClass,
          )}
        >
          <div className="flex items-center gap-3">
            <Skeleton className="h-9 w-9 shrink-0 rounded-xl" />
            <div className="min-w-0 flex-1 space-y-2">
              <Skeleton className="h-3.5 w-1/2" />
              <Skeleton className="h-3 w-3/4" />
            </div>
            <Skeleton className="h-3 w-12 shrink-0" />
          </div>
        </div>
      ))}
    </div>
  );
}
