export interface JourneyStep {
  stage: "Listed" | "Requested" | "Allocated" | "Picked up" | "Dropped";
  timestamp: string;
  actor: string;
  detail?: string;
  completed: boolean;
}

export interface FoodJourneyProps {
  steps: JourneyStep[];
  className?: string;
}

export function FoodJourney({ steps, className = "" }: FoodJourneyProps) {
  return (
    <ol
      aria-label="Food rescue journey"
      className={`flex flex-col gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4 ${className}`}
    >
      {steps.map((step, idx) => (
        <li key={`${step.stage}-${idx}`} className="flex items-baseline gap-3 text-sm">
          <span
            aria-hidden="true"
            className={`mt-1 h-2.5 w-2.5 shrink-0 rounded-full border-[1.5px] border-border-strong ${
              step.completed ? "bg-fg" : "bg-bg"
            }`}
          />
          <div className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-2 gap-y-0.5">
            <span
              className={`font-semibold ${
                step.completed ? "text-fg" : "text-fg-muted"
              }`}
            >
              {step.stage}
            </span>
            <span
              aria-hidden="true"
              className="hidden flex-1 border-b border-dotted border-border-strong sm:inline-block"
            />
            <span className="text-xs text-fg-muted">{step.actor}</span>
            <span className="font-mono text-xs tabular-nums text-fg-muted">
              {step.timestamp}
            </span>
          </div>
        </li>
      ))}
    </ol>
  );
}
