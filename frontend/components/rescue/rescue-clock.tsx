"use client";

import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Clock, Hourglass, Lock } from "lucide-react";

export type UrgencyLevel = "open" | "tight" | "critical" | "closed";

export interface RescueClockProps {
  urgencyLevel: UrgencyLevel;
  windowEndsAt: string;
  windowStartsAt?: string;
  serverTime?: string;
  className?: string;
}

const LEVEL_META: Record<
  UrgencyLevel,
  {
    label: string;
    Icon: typeof Clock;
    barClass: string;
    labelClass: string;
    defaultPct: number;
  }
> = {
  open: {
    label: "Open",
    Icon: Clock,
    barClass: "bg-fg",
    labelClass: "text-fg",
    defaultPct: 72,
  },
  tight: {
    label: "Tight",
    Icon: Hourglass,
    barClass: "bg-turmeric pattern-dots",
    labelClass: "text-fg font-semibold",
    defaultPct: 42,
  },
  critical: {
    label: "Critical",
    Icon: AlertTriangle,
    barClass: "bg-chili pattern-hatch",
    labelClass: "text-[var(--danger-text)] font-semibold",
    defaultPct: 16,
  },
  closed: {
    label: "Closed",
    Icon: Lock,
    barClass: "bg-transparent",
    labelClass: "text-fg-muted line-through",
    defaultPct: 0,
  },
};

function formatIstTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat("en-IN", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  }).format(date);
}

function formatRemaining(ms: number): string {
  if (ms <= 0) return "deadline passed";
  const totalMinutes = Math.floor(ms / 60_000);
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  if (hours > 0) return `${hours} h ${minutes} m left`;
  return `${Math.max(1, minutes)} m left`;
}

export function RescueClock({
  urgencyLevel,
  windowEndsAt,
  windowStartsAt,
  serverTime,
  className = "",
}: RescueClockProps) {
  const serverOffsetMs = useMemo(() => {
    if (!serverTime) return 0;
    const parsed = Date.parse(serverTime);
    return Number.isNaN(parsed) ? 0 : parsed - Date.now();
  }, [serverTime]);

  const [nowMs, setNowMs] = useState<number>(() => Date.now() + serverOffsetMs);

  useEffect(() => {
    setNowMs(Date.now() + serverOffsetMs);
    const id = window.setInterval(() => {
      setNowMs(Date.now() + serverOffsetMs);
    }, 30_000);
    return () => window.clearInterval(id);
  }, [serverOffsetMs]);

  const meta = LEVEL_META[urgencyLevel];
  const Icon = meta.Icon;
  const endMs = Date.parse(windowEndsAt);
  const remainingMs = Number.isNaN(endMs) ? 0 : endMs - nowMs;

  let pct = meta.defaultPct;
  if (urgencyLevel === "closed" || remainingMs <= 0) {
    pct = 0;
  } else if (windowStartsAt) {
    const startMs = Date.parse(windowStartsAt);
    if (!Number.isNaN(startMs) && endMs > startMs) {
      pct = Math.max(4, Math.min(100, Math.round((remainingMs / (endMs - startMs)) * 100)));
    }
  }

  const closesLabel = formatIstTime(windowEndsAt);
  const countdownText =
    urgencyLevel === "closed"
      ? `window closed ${closesLabel} IST`
      : `window closes ${closesLabel} IST · ${formatRemaining(remainingMs)}`;

  return (
    <div className={`flex flex-col gap-1.5 ${className}`}>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className={`inline-flex items-center gap-1.5 ${meta.labelClass}`}>
          <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={2} aria-hidden="true" />
          <span>{meta.label}</span>
        </span>
        <span className="font-mono tabular-nums text-fg-muted">{countdownText}</span>
      </div>

      <div
        role="progressbar"
        aria-label={`Time window status: ${meta.label}`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
        className="h-2.5 w-full overflow-hidden rounded-[2px] border border-border-strong bg-bg-sunk"
      >
        {pct > 0 && (
          <div
            className={`clock-bar-animate h-full ${meta.barClass}`}
            style={{ width: `${pct}%` }}
          />
        )}
      </div>
    </div>
  );
}
