import { useEffect } from 'react';
import { createPortal } from 'react-dom';

/**
 * ConfirmDialog — styled confirmation modal, replaces window.confirm().
 *
 * Props:
 *   open         {boolean}  — whether dialog is visible
 *   title        {string}   — bold heading
 *   message      {string}   — body description
 *   confirmLabel {string}   — confirm button text   (default "Delete")
 *   cancelLabel  {string}   — cancel button text    (default "Cancel")
 *   variant      {string}   — 'danger' | 'warning' | 'info'  (default 'danger')
 *   onConfirm    {fn}       — called on confirm click
 *   onCancel     {fn}       — called on cancel / Escape / backdrop click
 *   isLoading    {boolean}  — shows spinner, disables buttons
 */
export default function ConfirmDialog({
  open,
  title = 'Are you sure?',
  message,
  confirmLabel = 'Delete',
  cancelLabel = 'Cancel',
  variant = 'danger',
  onConfirm,
  onCancel,
  isLoading = false,
}) {
  /* Close on Escape */
  useEffect(() => {
    if (!open) return;
    const handler = (e) => { if (e.key === 'Escape') onCancel?.(); };
    document.addEventListener('keydown', handler);
    return () => document.removeEventListener('keydown', handler);
  }, [open, onCancel]);

  /* Lock body scroll */
  useEffect(() => {
    document.body.style.overflow = open ? 'hidden' : '';
    return () => { document.body.style.overflow = ''; };
  }, [open]);

  if (!open) return null;

  const variants = {
    danger: {
      iconBg: 'bg-red-50 text-red-500 dark:bg-red-500/10 dark:text-red-400',
      confirmBtn:
        'bg-red-600 hover:bg-red-700 text-white focus-visible:ring-red-500/40',
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" />
          <path d="M10 11v6M14 11v6" />
        </svg>
      ),
    },
    warning: {
      iconBg: 'bg-amber-50 text-amber-500 dark:bg-amber-500/10 dark:text-amber-400',
      confirmBtn:
        'bg-amber-500 hover:bg-amber-600 text-white focus-visible:ring-amber-500/40',
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
          <line x1="12" y1="9" x2="12" y2="13" />
          <line x1="12" y1="17" x2="12.01" y2="17" />
        </svg>
      ),
    },
    info: {
      iconBg: 'bg-indigo-50 text-indigo-500 dark:bg-indigo-500/10 dark:text-indigo-400',
      confirmBtn:
        'bg-indigo-600 hover:bg-indigo-700 text-white focus-visible:ring-indigo-500/40',
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="12" cy="12" r="10" />
          <line x1="12" y1="8" x2="12" y2="12" />
          <line x1="12" y1="16" x2="12.01" y2="16" />
        </svg>
      ),
    },
  };

  const v = variants[variant] ?? variants.danger;

  return createPortal(
    <>
      {/* Backdrop */}
      <div
        className="fixed inset-0 z-[9998]"
        style={{ backgroundColor: 'rgba(0,0,0,0.50)', backdropFilter: 'blur(4px)' }}
        onClick={onCancel}
      />

      {/* Dialog */}
      <div
        className="fixed inset-0 z-[9999] flex items-center justify-center p-4 pointer-events-none"
      >
        <div
          className="pointer-events-auto relative w-full max-w-[400px] overflow-hidden rounded-2xl border border-zinc-200/70 bg-white shadow-[0_32px_64px_-16px_rgba(0,0,0,0.35)] dark:border-white/[0.08] dark:bg-[#18181b]"
          style={{ animation: 'cdIn 0.2s cubic-bezier(0.34,1.4,0.64,1) both' }}
          role="alertdialog"
          aria-modal="true"
          aria-labelledby="cd-title"
        >
          {/* Top shimmer */}
          <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.07] to-transparent dark:via-white/[0.12]" />

          <div className="px-6 pb-6 pt-6">
            <div className="flex items-start gap-4">
              {/* Icon */}
              <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${v.iconBg}`}>
                {v.icon}
              </div>

              {/* Text */}
              <div className="min-w-0 flex-1 pt-0.5">
                <p id="cd-title" className="text-[15px] font-semibold leading-snug text-zinc-900 dark:text-zinc-50">
                  {title}
                </p>
                {message && (
                  <p className="mt-1.5 text-[13px] leading-relaxed text-zinc-500 dark:text-zinc-400">
                    {message}
                  </p>
                )}
              </div>
            </div>

            {/* Buttons */}
            <div className="mt-6 flex items-center justify-end gap-2.5">
              <button
                type="button"
                onClick={onCancel}
                disabled={isLoading}
                className="rounded-xl border border-zinc-200/70 px-4 py-2 text-[13px] font-medium text-zinc-700 transition-colors hover:bg-zinc-100 hover:text-zinc-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-zinc-400/30 disabled:cursor-not-allowed disabled:opacity-50 dark:border-white/[0.08] dark:text-zinc-300 dark:hover:bg-white/[0.06] dark:hover:text-zinc-100"
              >
                {cancelLabel}
              </button>

              <button
                type="button"
                onClick={onConfirm}
                disabled={isLoading}
                className={`rounded-xl px-4 py-2 text-[13px] font-semibold shadow-sm transition-all duration-150 focus:outline-none focus-visible:ring-2 disabled:cursor-not-allowed disabled:opacity-50 ${v.confirmBtn}`}
              >
                {isLoading ? (
                  <span className="flex items-center gap-1.5">
                    <svg className="h-3.5 w-3.5 animate-spin" viewBox="0 0 24 24" fill="none">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" />
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z" />
                    </svg>
                    Processing…
                  </span>
                ) : confirmLabel}
              </button>
            </div>
          </div>
        </div>
      </div>

      <style>{`
        @keyframes cdIn {
          from { opacity: 0; transform: scale(0.85) translateY(10px); }
          to   { opacity: 1; transform: scale(1)    translateY(0);    }
        }
      `}</style>
    </>,
    document.body
  );
}
