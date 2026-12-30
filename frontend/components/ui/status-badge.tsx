import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileEdit,
  Hourglass,
  Lock,
  Tag,
} from "lucide-react";

export type StatusBadgeVariant =
  | "open"
  | "tight"
  | "critical"
  | "closed"
  | "confirmed"
  | "draft"
  | "demo";

export interface StatusBadgeProps {
  variant: StatusBadgeVariant;
  label: string;
  className?: string;
}

const STYLES: Record<
  StatusBadgeVariant,
  { classes: string; Icon: typeof Clock }
> = {
  open: {
    classes: "bg-bg-raised text-fg border-[1.5px] border-border-strong",
    Icon: Clock,
  },
  tight: {
    classes:
      "bg-turmeric text-ink border-[1.5px] border-ink pattern-dots font-semibold",
    Icon: Hourglass,
  },
  critical: {
    classes:
      "bg-chili text-paper border-[1.5px] border-ink pattern-hatch font-semibold",
    Icon: AlertTriangle,
  },
  closed: {
    classes:
      "bg-bg-sunk text-fg-muted border-[1.5px] border-dashed border-border-strong line-through",
    Icon: Lock,
  },
  confirmed: {
    classes: "bg-leaf text-paper border-[1.5px] border-ink font-semibold",
    Icon: CheckCircle2,
  },
  draft: {
    classes: "bg-bg-sunk text-fg border border-border-strong",
    Icon: FileEdit,
  },
  demo: {
    classes:
      "bg-turmeric text-ink border-[1.5px] border-ink font-mono uppercase tracking-wider font-semibold",
    Icon: Tag,
  },
};

export function StatusBadge({
  variant,
  label,
  className = "",
}: StatusBadgeProps) {
  const { classes, Icon } = STYLES[variant];

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs leading-tight ${classes} ${className}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={2} aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
