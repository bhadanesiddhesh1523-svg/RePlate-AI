import { QrCode } from "lucide-react";
import { StatusBadge } from "@/components/ui/status-badge";

export interface HandoverStubProps {
  stage: "pickup" | "dropoff";
  code: string;
  ticketCode: string;
  counterpartyLabel: string;
  expiresAtLabel: string;
  className?: string;
}

export function HandoverStub({
  stage,
  code,
  ticketCode,
  counterpartyLabel,
  expiresAtLabel,
  className = "",
}: HandoverStubProps) {
  const title = stage === "pickup" ? "Pickup handover stub" : "Drop-off handover stub";
  const instruction =
    stage === "pickup"
      ? "Show this code to the donor only at physical pickup."
      : "Show this code to the NGO only at physical drop-off.";

  return (
    <section
      aria-label={title}
      className={`rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4 ${className}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-dashed border-border-strong pb-3">
        <div>
          <p className="font-mono text-xs uppercase tracking-wider text-fg-muted">
            {ticketCode}
          </p>
          <h3 className="font-display text-lg font-bold tracking-tight text-fg">
            {title}
          </h3>
        </div>
        <StatusBadge
          variant={stage === "pickup" ? "tight" : "confirmed"}
          label={stage === "pickup" ? "Pickup" : "Drop-off"}
        />
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <span className="text-xs text-fg-muted">{counterpartyLabel}</span>
          <p
            aria-label={`6-digit handover code ${code}`}
            className="font-mono text-3xl font-semibold tracking-[0.22em] tabular-nums text-fg"
          >
            {code}
          </p>
          <span className="font-mono text-xs text-fg-muted">{expiresAtLabel}</span>
        </div>

        <div
          role="img"
          aria-label="Handover QR code"
          className="flex h-20 w-20 shrink-0 items-center justify-center rounded-[2px] border-[1.5px] border-border-strong bg-paper text-ink"
        >
          <QrCode className="h-14 w-14" strokeWidth={1.5} aria-hidden="true" />
        </div>
      </div>

      <p className="mt-3 text-xs text-fg-muted">{instruction}</p>
    </section>
  );
}
