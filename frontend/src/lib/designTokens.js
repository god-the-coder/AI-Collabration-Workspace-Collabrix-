import clsx from "clsx";

export function cn(...inputs) {
  return clsx(inputs);
}

export const DESIGN_TOKENS = {
  surface: {
    card: "relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]",
    elevated:
      "relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white shadow-[0_20px_50px_-12px_rgba(0,0,0,0.22)] dark:border-white/[0.08] dark:bg-[#111218] dark:shadow-[0_24px_60px_-12px_rgba(0,0,0,0.6)]",
    hairline:
      "pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.05] to-transparent dark:via-white/[0.08]",
  },
  typography: {
    pageTitle:
      "text-[22px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-50 sm:text-[24px]",
    pageSubtitle: "mt-1 text-[13.5px] text-zinc-500 dark:text-zinc-400",
    sectionTitle: "text-[15px] font-semibold text-zinc-900 dark:text-zinc-100",
    label: "text-[12.5px] font-medium text-zinc-700 dark:text-zinc-300",
  },
  layout: {
    pageContainer: "mx-auto max-w-[1200px] px-6 py-6 lg:px-8",
  },
  tones: {
    neutral: "bg-zinc-100 text-zinc-700 dark:bg-white/[0.07] dark:text-zinc-300",
    indigo: "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-300",
    violet: "bg-violet-50 text-violet-700 dark:bg-violet-500/10 dark:text-violet-300",
    emerald: "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400",
    amber: "bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-400",
    red: "bg-red-50 text-red-700 dark:bg-red-500/10 dark:text-red-400",
    cyan: "bg-cyan-50 text-cyan-700 dark:bg-cyan-500/10 dark:text-cyan-300",
  },
};
