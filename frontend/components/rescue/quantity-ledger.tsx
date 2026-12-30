export interface QuantityLedgerProps {
  posted: number;
  requested: number;
  allocated: number;
  collected: number;
  distributed?: number;
  unit: string;
  label?: string;
  className?: string;
}

export function QuantityLedger({
  posted,
  requested,
  allocated,
  collected,
  distributed,
  unit,
  label = "Quantity ledger",
  className = "",
}: QuantityLedgerProps) {
  const columns = [
    { label: "Posted", value: posted },
    { label: "Requested", value: requested },
    { label: "Allocated", value: allocated },
    { label: "Collected", value: collected },
  ];

  if (typeof distributed === "number") {
    columns.push({ label: "Distributed", value: distributed });
  }

  return (
    <div
      tabIndex={0}
      role="region"
      aria-label={label}
      className={`overflow-x-auto rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised ${className}`}
    >
      <table className="w-full border-collapse text-left">
        <thead>
          <tr className="border-b border-border bg-bg-sunk">
            {columns.map((col) => (
              <th
                key={col.label}
                scope="col"
                className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-fg-muted"
              >
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr>
            {columns.map((col) => (
              <td
                key={col.label}
                className="px-3 py-2.5 font-mono text-base font-semibold tabular-nums text-fg"
              >
                {col.value}{" "}
                <span className="text-xs font-normal text-fg-muted">{unit}</span>
              </td>
            ))}
          </tr>
        </tbody>
      </table>
    </div>
  );
}
