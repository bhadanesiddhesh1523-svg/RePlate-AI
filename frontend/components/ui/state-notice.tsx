import { AlertCircle, Inbox } from "lucide-react";
import { Button } from "./button";

export interface EmptyStateProps {
  title?: string;
  description?: string;
  actionLabel?: string;
  onAction?: () => void;
}

export function EmptyState({
  title = "No donations need action right now.",
  description = "Published listings and incoming requests will appear here sorted by pickup deadline. Create a listing or check back shortly.",
  actionLabel,
  onAction,
}: EmptyStateProps) {
  return (
    <div
      role="status"
      className="flex flex-col items-start gap-3 rounded-[2px] border-[1.5px] border-dashed border-border-strong bg-bg-sunk p-6"
    >
      <div className="flex items-center gap-2 text-fg">
        <Inbox className="h-5 w-5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
        <h2 className="font-display text-lg font-bold tracking-tight">{title}</h2>
      </div>
      <p className="max-w-prose text-sm text-fg-muted">{description}</p>
      {actionLabel && onAction && (
        <Button variant="secondary" size="sm" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
    </div>
  );
}

export interface ErrorStateProps {
  title?: string;
  description?: string;
  retryLabel?: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = "Couldn't save the listing.",
  description = "Your draft is kept. Check required fields and your connection, then try again.",
  retryLabel = "Try again",
  onRetry,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-3 rounded-[2px] border-[1.5px] border-chili bg-bg-raised p-6"
    >
      <div className="flex items-center gap-2 text-[var(--danger-text)]">
        <AlertCircle className="h-5 w-5 shrink-0" strokeWidth={2} aria-hidden="true" />
        <h2 className="font-display text-lg font-bold tracking-tight">{title}</h2>
      </div>
      <p className="max-w-prose text-sm text-fg">{description}</p>
      {onRetry && (
        <Button variant="danger" size="sm" onClick={onRetry}>
          {retryLabel}
        </Button>
      )}
    </div>
  );
}

export function LoadingState({ label = "Loading dispatch queue..." }: { label?: string }) {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label={label}
      className="flex flex-col gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-5"
    >
      <span className="sr-only">{label}</span>
      <div className="flex items-center justify-between gap-4">
        <div className="h-4 w-28 animate-pulse rounded-[2px] bg-bg-sunk" />
        <div className="h-5 w-20 animate-pulse rounded-full bg-bg-sunk" />
      </div>
      <div className="h-6 w-3/4 animate-pulse rounded-[2px] bg-bg-sunk" />
      <div className="h-3 w-full animate-pulse rounded-[2px] bg-bg-sunk" />
      <div className="flex items-center justify-between gap-4 pt-1">
        <div className="h-4 w-36 animate-pulse rounded-[2px] bg-bg-sunk" />
        <div className="h-11 w-28 animate-pulse rounded-[6px] bg-bg-sunk" />
      </div>
    </div>
  );
}
