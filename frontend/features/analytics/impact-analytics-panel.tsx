"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { QuantityLedger } from "@/components/rescue/quantity-ledger";
import { ErrorState, LoadingState } from "@/components/ui/state-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiFetch } from "@/lib/api-client";

interface CategoryDemand {
  category: string;
  records: number;
  total_requested: number;
  total_served: number;
  unit: string;
}

interface ImpactAnalytics {
  posted_quantity: number;
  requested_quantity: number;
  allocated_quantity: number;
  collected_quantity: number;
  distributed_quantity: number;
  has_recipient_confirmation: boolean;
  at_risk_listings_count: number;
  failed_or_cancelled_deliveries_count: number;
  organizations_awaiting_verification: number;
  open_incidents_count: number;
  demand_records_count: number;
  demand_by_category: CategoryDemand[];
  forecast: {
    status: "insufficient_data" | "baseline_available";
    coverage_days: number;
    required_days: number;
    predicted_next_day_qty: number | null;
    mae: number | null;
    rmse: number | null;
    uncertainty_note: string;
    evaluation_plan: string;
  };
}

export function ImpactAnalyticsPanel() {
  const tErr = useTranslations("states.error");
  const [data, setData] = useState<ImpactAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await apiFetch<ImpactAnalytics>("/api/v1/analytics/impact");
      setData(resp);
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("loadAnalyticsDesc"));
    } finally {
      setLoading(false);
    }
  }, [tErr]);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) return <LoadingState label="Loading verified analytics..." />;
  if (error) {
    return (
      <ErrorState
        title="Analytics unavailable."
        description={error}
        onRetry={() => void load()}
      />
    );
  }
  if (!data) return null;

  return (
    <section
      aria-label="Verified rescue analytics"
      className="flex flex-col gap-4 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2">
        <div>
          <h2 className="font-display text-lg font-bold tracking-tight">
            Verified coordination ledger
          </h2>
          <p className="text-xs text-fg-muted">
            Derived strictly from recorded database events. Stages are never merged or converted to meals.
          </p>
        </div>
        <span className="font-mono text-xs text-fg-muted">
          At risk: {data.at_risk_listings_count} · Failed/cancelled pickups:{" "}
          {data.failed_or_cancelled_deliveries_count}
        </span>
      </div>

      <QuantityLedger
        posted={Number(data.posted_quantity)}
        requested={Number(data.requested_quantity)}
        allocated={Number(data.allocated_quantity)}
        collected={Number(data.collected_quantity)}
        distributed={
          data.has_recipient_confirmation ? Number(data.distributed_quantity) : undefined
        }
        unit="mixed"
      />
      <p className="text-xs text-fg-muted">
        Note: aggregate ledger totals reflect the sum across listed units; review the per-unit
        category table below whenever mixed units (e.g. kg and boxes) are present.
      </p>

      {data.demand_by_category.length > 0 && (
        <div
          tabIndex={0}
          role="region"
          aria-label="Demand by category and unit"
          className="overflow-x-auto rounded-[2px] border border-border bg-bg"
        >
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-border bg-bg-sunk uppercase tracking-wider text-fg-muted">
                <th scope="col" className="px-3 py-2">Category</th>
                <th scope="col" className="px-3 py-2">Records</th>
                <th scope="col" className="px-3 py-2">Requested</th>
                <th scope="col" className="px-3 py-2">Served</th>
                <th scope="col" className="px-3 py-2">Unit</th>
              </tr>
            </thead>
            <tbody>
              {data.demand_by_category.map((row) => (
                <tr key={`${row.category}-${row.unit}`} className="border-b border-border last:border-b-0">
                  <td className="px-3 py-2 font-medium">{row.category}</td>
                  <td className="px-3 py-2 font-mono tabular-nums">{row.records}</td>
                  <td className="px-3 py-2 font-mono tabular-nums">{row.total_requested}</td>
                  <td className="px-3 py-2 font-mono tabular-nums">{row.total_served}</td>
                  <td className="px-3 py-2 font-mono text-fg-muted">{row.unit}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="rounded-[2px] border border-border bg-bg-sunk p-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-mono uppercase text-fg-muted">Demand forecast</span>
          <StatusBadge
            variant={data.forecast.status === "baseline_available" ? "open" : "draft"}
            label={
              data.forecast.status === "baseline_available"
                ? "Moving-average baseline"
                : "Insufficient data"
            }
          />
        </div>
        <p className="mt-2 text-fg">{data.forecast.uncertainty_note}</p>
        <p className="mt-1 font-mono text-fg-muted">
          Coverage: {data.forecast.coverage_days}/{data.forecast.required_days} days ·{" "}
          {data.forecast.evaluation_plan}
        </p>
        {data.forecast.status === "baseline_available" &&
          data.forecast.predicted_next_day_qty !== null && (
            <p className="mt-1 font-mono text-fg">
              Baseline next-day demand: {data.forecast.predicted_next_day_qty} (MAE{" "}
              {data.forecast.mae ?? "n/a"}, RMSE {data.forecast.rmse ?? "n/a"})
            </p>
          )}
      </div>
    </section>
  );
}
