import type { ReactNode } from "react";
import { MapPin, Utensils } from "lucide-react";
import { LoadingState } from "@/components/ui/state-notice";
import { StatusBadge, type StatusBadgeVariant } from "@/components/ui/status-badge";
import { RescueClock, type UrgencyLevel } from "./rescue-clock";

export interface TicketQuantity {
  value: number;
  unit: string;
}

export interface RescueTicketProps {
  ticketCode: string;
  donorName: string;
  title: string;
  quantity: TicketQuantity;
  diet: "Veg" | "Non-Veg" | "Vegan" | "Mixed";
  urgencyLevel: UrgencyLevel;
  windowEndsAt: string;
  windowStartsAt?: string;
  serverTime?: string;
  areaLabel: string;
  status: {
    variant: StatusBadgeVariant;
    label: string;
  };
  actions?: ReactNode;
  isDemo?: boolean;
  selected?: boolean;
  disabled?: boolean;
  skeleton?: boolean;
  className?: string;
}

export function RescueTicket({
  ticketCode,
  donorName,
  title,
  quantity,
  diet,
  urgencyLevel,
  windowEndsAt,
  windowStartsAt,
  serverTime,
  areaLabel,
  status,
  actions,
  isDemo = false,
  selected = false,
  disabled = false,
  skeleton = false,
  className = "",
}: RescueTicketProps) {
  if (skeleton) {
    return <LoadingState label="Loading rescue ticket..." />;
  }

  const isClosed = disabled || urgencyLevel === "closed";

  return (
    <article
      aria-label={`Rescue ticket ${ticketCode}: ${title}`}
      className={`ticket-perforated ticket-lift relative flex flex-col gap-3 rounded-[2px] border-[1.5px] px-5 py-4 ${
        selected
          ? "border-ink bg-bg-raised ring-2 ring-turmeric"
          : isClosed
          ? "border-dashed border-border-strong bg-bg-raised"
          : "border-border-strong bg-bg-raised"
      } ${className}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-xs font-semibold tracking-wide text-fg-muted">
            {ticketCode}
          </span>
          {isDemo && <StatusBadge variant="demo" label="DEMO" />}
        </div>
        <StatusBadge variant={status.variant} label={status.label} />
      </div>

      <div className="flex flex-col gap-1">
        <p className="text-xs font-medium uppercase tracking-wider text-fg-muted">
          {donorName}
        </p>
        <h3 className="font-display text-xl font-bold leading-snug tracking-tight text-fg">
          {title}
        </h3>
      </div>

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="inline-flex items-center rounded-[2px] border border-border-strong bg-bg-sunk px-2 py-0.5 font-mono font-semibold tabular-nums text-fg">
          {quantity.value} {quantity.unit}
        </span>
        <span className="inline-flex items-center gap-1 rounded-[2px] border border-border bg-bg px-2 py-0.5 text-fg-muted">
          <Utensils className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
          <span>{diet}</span>
        </span>
        <span className="inline-flex items-center gap-1 text-fg-muted">
          <MapPin className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
          <span>{areaLabel}</span>
        </span>
      </div>

      <RescueClock
        urgencyLevel={urgencyLevel}
        windowEndsAt={windowEndsAt}
        windowStartsAt={windowStartsAt}
        serverTime={serverTime}
      />

      {actions && (
        <div className="flex flex-wrap items-center justify-end gap-2 border-t border-dashed border-border pt-3">
          {actions}
        </div>
      )}
    </article>
  );
}
