import { cn, DESIGN_TOKENS } from "../../lib/designTokens";

export function PageContainer({ className = "", children }) {
  return (
    <div className={cn(DESIGN_TOKENS.layout.pageContainer, className)}>
      {children}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions, className = "" }) {
  return (
    <div
      className={cn(
        "flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between",
        className,
      )}
    >
      <div>
        <h1 className={DESIGN_TOKENS.typography.pageTitle}>{title}</h1>
        {subtitle && (
          <p className={DESIGN_TOKENS.typography.pageSubtitle}>{subtitle}</p>
        )}
      </div>
      {actions && (
        <div className="flex shrink-0 items-center gap-2">{actions}</div>
      )}
    </div>
  );
}
