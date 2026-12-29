import { useEffect } from "react";
import { cn, DESIGN_TOKENS } from "../../lib/designTokens";

export default function Modal({
  open = true,
  onClose,
  title,
  subtitle,
  maxWidth = "max-w-lg",
  children,
  footer,
}) {
  useEffect(() => {
    if (!open || !onClose) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      <div
        aria-hidden="true"
        className="fixed inset-0 bg-zinc-900/40 backdrop-blur-sm dark:bg-black/60"
      />
      <div
        role="dialog"
        aria-modal="true"
        onClick={(e) => e.stopPropagation()}
        className={cn(DESIGN_TOKENS.surface.elevated, "w-full", maxWidth)}
      >
        <div className={DESIGN_TOKENS.surface.hairline} />
        {(title || onClose) && (
          <div className="flex items-start justify-between border-b border-zinc-100 px-5 py-4 dark:border-white/[0.06]">
            <div>
              {title && (
                <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">
                  {title}
                </h2>
              )}
              {subtitle && (
                <p className="mt-0.5 text-[12px] text-zinc-500 dark:text-zinc-400">
                  {subtitle}
                </p>
              )}
            </div>
            {onClose && (
              <button
                type="button"
                onClick={onClose}
                aria-label="Close modal"
                className="flex h-8 w-8 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-600 dark:hover:bg-white/[0.06] dark:hover:text-zinc-200"
              >
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="18" y1="6" x2="6" y2="18" />
                  <line x1="6" y1="6" x2="18" y2="18" />
                </svg>
              </button>
            )}
          </div>
        )}

        <div className="max-h-[75vh] overflow-y-auto px-5 py-4">{children}</div>

        {footer && (
          <div className="flex items-center justify-end gap-2 border-t border-zinc-100 px-5 py-3.5 dark:border-white/[0.06]">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}
