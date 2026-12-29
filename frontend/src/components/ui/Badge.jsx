import { cn, DESIGN_TOKENS } from "../../lib/designTokens";

const DOT_TONES = {
  neutral: "bg-zinc-400",
  indigo: "bg-indigo-500",
  violet: "bg-violet-500",
  emerald: "bg-emerald-500",
  amber: "bg-amber-500",
  red: "bg-red-500",
  cyan: "bg-cyan-500",
};

export default function Badge({
  tone = "neutral",
  dot = false,
  className = "",
  children,
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium",
        DESIGN_TOKENS.tones[tone] || DESIGN_TOKENS.tones.neutral,
        className,
      )}
    >
      {dot && (
        <span
          aria-hidden="true"
          className={cn("h-1.5 w-1.5 rounded-full", DOT_TONES[tone] || DOT_TONES.neutral)}
        />
      )}
      {children}
    </span>
  );
}
