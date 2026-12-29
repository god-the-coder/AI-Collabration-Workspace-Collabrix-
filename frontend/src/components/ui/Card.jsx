import { cn, DESIGN_TOKENS } from "../../lib/designTokens";

export function Card({ className = "", children, padded = true, ...props }) {
  return (
    <div
      className={cn(
        DESIGN_TOKENS.surface.card,
        padded && "p-5 sm:p-6",
        className,
      )}
      {...props}
    >
      <div className={DESIGN_TOKENS.surface.hairline} />
      {children}
    </div>
  );
}

export function CardHeader({ className = "", children }) {
  return (
    <div className={cn("mb-4 flex items-start justify-between gap-3", className)}>
      {children}
    </div>
  );
}

export function CardTitle({ className = "", children }) {
  return <h2 className={cn(DESIGN_TOKENS.typography.sectionTitle, className)}>{children}</h2>;
}

export default Card;
