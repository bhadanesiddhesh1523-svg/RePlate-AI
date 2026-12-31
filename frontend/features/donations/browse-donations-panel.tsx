"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { RescueMap } from "@/components/rescue/rescue-map";
import { RescueTicket } from "@/components/rescue/rescue-ticket";
import type { UrgencyLevel } from "@/components/rescue/rescue-clock";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/state-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import { DeliveryDispatchPanel } from "@/features/deliveries/delivery-dispatch-panel";
import { apiFetch } from "@/lib/api-client";

interface OrgSummary {
  id: string;
  type: "donor" | "ngo";
  display_name: string;
  verification_status: string;
}

interface SafetySummary {
  food_source: string;
  allergens: string[];
  allergens_known: boolean;
  storage_condition: string;
  handling_declaration: boolean;
  is_packaged: boolean;
  package_label_notes: string | null;
}

interface DonationItem {
  id: string;
  ticket_code: string;
  donor_name: string;
  title: string;
  description: string | null;
  category: string;
  diet_type: "Veg" | "Non-Veg" | "Vegan" | "Mixed";
  quantity_total: number;
  quantity_available: number;
  unit: string;
  prepared_at: string;
  declared_last_consumption_at: string;
  pickup_start_at: string;
  pickup_end_at: string;
  urgency_level: UrgencyLevel;
  fulfilment_status: string;
  is_requestable: boolean;
  area_label: string;
  public_lat: number | null;
  public_lon: number | null;
  distance_km: number | null;
  exact_address: string | null;
  contact_phone: string | null;
  lifecycle_status: string;
  safety: SafetySummary | null;
  server_time: string;
}

interface RequestItem {
  id: string;
  listing_id: string;
  ngo_org_id: string;
  requested_quantity: number;
  status: string;
  message: string | null;
}

interface AllocationItem {
  id: string;
  listing_id: string;
  ngo_org_id: string;
  quantity: number;
  status: string;
  reservation_expires_at: string;
}

interface MatchRecommendation {
  listing_id: string;
  ticket_code: string;
  title: string;
  donor_name: string;
  distance_km: number | null;
  estimated_travel_minutes: number;
  score: number;
  weights_version: number;
}

interface MatchExplanation {
  listing_id: string;
  ticket_code: string;
  weights_version: number;
  score: number;
  breakdown: Record<string, number>;
  summary: string;
  highlights: string[];
  advisory_notice: string;
}

export function BrowseDonationsPanel({ ngoOrgId }: { ngoOrgId?: string }) {
  const tEmpty = useTranslations("states.empty");
  const tErr = useTranslations("states.error");
  const tOk = useTranslations("states.success");
  const activeLocale = useLocale();
  const assistantLanguage: "en" | "hi" | "mr" =
    activeLocale === "hi" || activeLocale === "mr" ? activeLocale : "en";
  const [resolvedNgoOrgId, setResolvedNgoOrgId] = useState<string | undefined>(ngoOrgId);
  const [unverifiedNgo, setUnverifiedNgo] = useState(false);
  const [items, setItems] = useState<DonationItem[]>([]);
  const [recommendations, setRecommendations] = useState<MatchRecommendation[]>([]);
  const [matchExplanation, setMatchExplanation] = useState<MatchExplanation | null>(null);
  const [requests, setRequests] = useState<RequestItem[]>([]);
  const [allocations, setAllocations] = useState<AllocationItem[]>([]);
  const [acceptedDetails, setAcceptedDetails] = useState<Record<string, DonationItem>>({});

  const [dietFilter, setDietFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [queryText, setQueryText] = useState("");
  const [radiusKm, setRadiusKm] = useState("");
  const [requestableOnly, setRequestableOnly] = useState(true);
  const [requestedQty, setRequestedQty] = useState<Record<string, string>>({});

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      let activeNgoId = ngoOrgId;
      let ngoLat: number | null = null;
      let ngoLon: number | null = null;
      const orgs = await apiFetch<
        (OrgSummary & { public_lat: number | null; public_lon: number | null })[]
      >("/api/v1/organizations/me");
      if (!activeNgoId) {
        const approved = orgs.find(
          (o) => o.type === "ngo" && o.verification_status === "approved"
        );
        const anyNgo = orgs.find((o) => o.type === "ngo");
        setUnverifiedNgo(Boolean(anyNgo && !approved));
        activeNgoId = approved?.id;
        ngoLat = approved?.public_lat ?? null;
        ngoLon = approved?.public_lon ?? null;
        setResolvedNgoOrgId(activeNgoId);
      } else {
        const matchOrg = orgs.find((o) => o.id === activeNgoId);
        ngoLat = matchOrg?.public_lat ?? null;
        ngoLon = matchOrg?.public_lon ?? null;
      }

      if (!activeNgoId) {
        setItems([]);
        setRecommendations([]);
        setRequests([]);
        setAllocations([]);
        return;
      }

      const params = new URLSearchParams({ status: "published" });
      if (dietFilter) params.set("diet_type", dietFilter);
      if (categoryFilter) params.set("category", categoryFilter);
      if (queryText.trim()) params.set("q", queryText.trim());
      if (requestableOnly) params.set("requestable_only", "true");
      if (ngoLat !== null && ngoLon !== null) {
        params.set("near_lat", String(ngoLat));
        params.set("near_lon", String(ngoLon));
        if (radiusKm) params.set("radius_km", radiusKm);
      }

      const [data, recs, reqs, allocs] = await Promise.all([
        apiFetch<DonationItem[]>(`/api/v1/donations?${params.toString()}`),
        apiFetch<MatchRecommendation[]>(
          `/api/v1/matching/recommendations?ngo_org_id=${activeNgoId}`
        ),
        apiFetch<RequestItem[]>("/api/v1/requests"),
        apiFetch<AllocationItem[]>("/api/v1/allocations"),
      ]);
      setItems(data);
      setRecommendations(recs);
      setRequests(reqs);
      setAllocations(allocs);

      const activeListingIds = Array.from(
        new Set(
          allocs
            .filter((a) => ["reserved", "confirmed", "collected", "distributed"].includes(a.status))
            .map((a) => a.listing_id)
        )
      );
      if (activeListingIds.length > 0) {
        const details = await Promise.all(
          activeListingIds.map((id) => apiFetch<DonationItem>(`/api/v1/donations/${id}`))
        );
        const nextMap: Record<string, DonationItem> = {};
        for (const d of details) {
          nextMap[d.id] = d;
        }
        setAcceptedDetails(nextMap);
      } else {
        setAcceptedDetails({});
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("loadDonationsDesc"));
    } finally {
      setLoading(false);
    }
  }, [ngoOrgId, dietFilter, categoryFilter, queryText, radiusKm, requestableOnly, tErr]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleRequest = async (listing: DonationItem) => {
    if (!resolvedNgoOrgId) {
      setError(tEmpty("ngoUnverifiedDesc"));
      return;
    }
    setError(null);
    setNotice(null);
    const qtyVal = Number(requestedQty[listing.id] ?? listing.quantity_available);
    try {
      await apiFetch(`/api/v1/donations/${listing.id}/requests`, {
        method: "POST",
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({
          ngo_org_id: resolvedNgoOrgId,
          requested_quantity: qtyVal,
        }),
      });
      setNotice(tOk("requestSubmitted", { ticketCode: listing.ticket_code }));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("submitRequestDesc"));
    }
  };

  const handleCancelRequest = async (requestId: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/requests/${requestId}/cancel`, { method: "POST" });
      setNotice(tOk("requestWithdrawn"));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("cancelRequestDesc"));
    }
  };

  const handleConfirmAllocation = async (allocId: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/allocations/${allocId}/confirm`, {
        method: "POST",
        headers: { "Idempotency-Key": crypto.randomUUID() },
      });
      setNotice(tOk("reservationConfirmed"));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("confirmAllocationDesc"));
    }
  };

  const handleReleaseAllocation = async (allocId: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/allocations/${allocId}/release`, {
        method: "POST",
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({ reason: "Released by NGO staff" }),
      });
      setNotice(tOk("allocationReleased"));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("releaseAllocationDesc"));
    }
  };

  const handleConfirmDistributed = async (allocId: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/allocations/${allocId}/distribute`, { method: "POST" });
      setNotice(tOk("distributionConfirmed"));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("confirmDistributionDesc"));
    }
  };

  const handleReportConcern = async (listingId: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/api/v1/incidents", {
        method: "POST",
        body: JSON.stringify({
          listing_id: listingId,
          category: "temperature_storage_issue",
          description: "Participant reported a food-handling concern for admin review.",
        }),
      });
      setNotice(tOk("safetyConcernSubmitted"));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("reportConcernDesc"));
    }
  };

  const handleExplainMatch = async (listingId: string) => {
    if (!resolvedNgoOrgId) return;
    setError(null);
    try {
      const exp = await apiFetch<MatchExplanation>("/api/v1/ai/explain-match", {
        method: "POST",
        body: JSON.stringify({
          listing_id: listingId,
          ngo_org_id: resolvedNgoOrgId,
          language: assistantLanguage,
        }),
      });
      setMatchExplanation(exp);
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("explainMatchDesc"));
    }
  };

  if (loading) return <LoadingState label="Loading published donations..." />;

  if (!resolvedNgoOrgId) {
    return (
      <div className="flex flex-col gap-4">
        <EmptyState
          title={
            unverifiedNgo
              ? tEmpty("ngoUnverifiedTitle")
              : "Approved NGO organization required."
          }
          description={tEmpty("ngoUnverifiedDesc")}
        />
        <div>
          <Link
            href="/dashboard?role=ngo&tab=org"
            className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-border-strong bg-turmeric px-4 text-sm font-semibold text-ink"
          >
            Check organization status
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <section className="grid gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4 md:grid-cols-5">
        <Input
          label="Search food or donor"
          value={queryText}
          onChange={(e) => setQueryText(e.target.value)}
          placeholder="Title, ticket code..."
        />
        <div className="flex flex-col gap-1.5">
          <label htmlFor="filter-diet" className="text-sm font-medium text-fg">
            Diet type
          </label>
          <select
            id="filter-diet"
            value={dietFilter}
            onChange={(e) => setDietFilter(e.target.value)}
            className="min-h-11 rounded-[6px] border-[1.5px] border-border-strong bg-bg-raised px-3 text-base text-fg"
          >
            <option value="">All diets</option>
            <option value="Veg">Veg</option>
            <option value="Vegan">Vegan</option>
            <option value="Non-Veg">Non-Veg</option>
            <option value="Mixed">Mixed</option>
          </select>
        </div>
        <div className="flex flex-col gap-1.5">
          <label htmlFor="filter-cat" className="text-sm font-medium text-fg">
            Category
          </label>
          <select
            id="filter-cat"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="min-h-11 rounded-[6px] border-[1.5px] border-border-strong bg-bg-raised px-3 text-base text-fg"
          >
            <option value="">All categories</option>
            <option value="cooked_meal">Cooked meal</option>
            <option value="packaged_food">Packaged food</option>
            <option value="bakery">Bakery</option>
            <option value="produce">Fresh produce</option>
            <option value="dry_rations">Dry rations</option>
          </select>
        </div>
        <Input
          label="Max distance (km)"
          type="number"
          min="1"
          max="200"
          value={radiusKm}
          onChange={(e) => setRadiusKm(e.target.value)}
          placeholder="Any"
        />
        <label className="flex items-end gap-2 pb-2 text-sm">
          <input
            type="checkbox"
            checked={requestableOnly}
            onChange={(e) => setRequestableOnly(e.target.checked)}
            className="h-5 w-5"
          />
          <span>Requestable now only</span>
        </label>
      </section>

      {recommendations.length > 0 && (
        <section className="rounded-[2px] border border-border-strong bg-bg-sunk p-3 text-xs">
          <p className="font-mono uppercase text-fg-muted">
            Feasible matches (advisory ranking v{recommendations[0].weights_version})
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {recommendations.slice(0, 4).map((rec) => (
              <button
                key={rec.listing_id}
                type="button"
                onClick={() => void handleExplainMatch(rec.listing_id)}
                className="min-h-11 rounded-[2px] border border-border-strong bg-bg-raised px-2.5 py-1 font-mono hover:bg-bg"
              >
                {rec.ticket_code} · score {(rec.score * 100).toFixed(0)}%
                {rec.distance_km !== null
                  ? ` · ${rec.distance_km.toFixed(1)} km (~${rec.estimated_travel_minutes}m)`
                  : ""}{" "}
                · Explain
              </button>
            ))}
          </div>
          {matchExplanation && (
            <div className="mt-3 rounded-[2px] border border-border-strong bg-bg-raised p-3 text-sm">
              <p className="font-semibold text-fg">{matchExplanation.summary}</p>
              <ul className="mt-1 flex flex-wrap gap-2 font-mono text-xs text-fg-muted">
                {matchExplanation.highlights.map((h) => (
                  <li key={h} className="rounded-[2px] border border-border px-2 py-0.5">
                    {h}
                  </li>
                ))}
              </ul>
              <p className="mt-1 text-xs text-fg-muted">{matchExplanation.advisory_notice}</p>
            </div>
          )}
        </section>
      )}

      {items.length > 0 && (
        <RescueMap
          pins={items.map((item) => ({
            id: item.id,
            ticketCode: item.ticket_code,
            title: item.title,
            areaLabel: item.area_label,
            publicLat: item.public_lat,
            publicLon: item.public_lon,
            distanceKm: item.distance_km,
            urgencyLabel: item.urgency_level,
          }))}
        />
      )}

      {error && (
        <ErrorState
          title="Couldn't complete donation action."
          description={error}
          onRetry={() => void load()}
        />
      )}
      {notice && (
        <p className="rounded-[2px] border border-leaf bg-bg-raised px-3 py-2 text-sm text-fg">
          {notice}
        </p>
      )}

      {items.length === 0 ? (
        <EmptyState
          title={tEmpty("ngoNoMatchesTitle")}
          description={tEmpty("ngoNoMatchesDesc")}
        />
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {items.map((item) => (
            <div key={item.id} className="flex flex-col gap-2">
              <RescueTicket
                ticketCode={item.ticket_code}
                donorName={item.donor_name}
                title={item.title}
                quantity={{ value: item.quantity_available, unit: item.unit }}
                diet={item.diet_type}
                urgencyLevel={item.urgency_level}
                windowStartsAt={item.pickup_start_at}
                windowEndsAt={item.pickup_end_at}
                serverTime={item.server_time}
                areaLabel={`${item.area_label}${
                  typeof item.distance_km === "number"
                    ? ` · ~${item.distance_km.toFixed(1)} km`
                    : ""
                } · exact address shown after acceptance`}
                status={{
                  variant:
                    item.urgency_level === "critical"
                      ? "critical"
                      : item.urgency_level === "tight"
                      ? "tight"
                      : "open",
                  label: `${item.lifecycle_status} · ${item.fulfilment_status}`,
                }}
                actions={
                  item.is_requestable ? (
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="number"
                        step="0.5"
                        min="0.5"
                        max={item.quantity_available}
                        aria-label={`Request quantity for ${item.ticket_code}`}
                        value={requestedQty[item.id] ?? String(item.quantity_available)}
                        onChange={(e) =>
                          setRequestedQty((prev) => ({ ...prev, [item.id]: e.target.value }))
                        }
                        className="min-h-11 w-24 rounded-[6px] border border-border-strong bg-bg px-2 font-mono text-sm"
                      />
                      <Button size="sm" onClick={() => void handleRequest(item)}>
                        Request pickup
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => void handleReportConcern(item.id)}
                      >
                        Report concern
                      </Button>
                    </div>
                  ) : (
                    <StatusBadge variant="closed" label="Not requestable" />
                  )
                }
              />
              {item.safety && (
                <div className="rounded-[2px] border border-border bg-bg-sunk px-3 py-2 text-xs text-fg-muted">
                  <p>
                    <strong className="text-fg">Donor declaration:</strong>{" "}
                    {item.safety.food_source} · {item.safety.storage_condition} · Consume by{" "}
                    {new Date(item.declared_last_consumption_at).toLocaleString("en-IN", {
                      timeZone: "Asia/Kolkata",
                    })}{" "}
                    IST
                  </p>
                  <p>
                    Allergens:{" "}
                    {item.safety.allergens.length > 0
                      ? item.safety.allergens.join(", ")
                      : item.safety.allergens_known
                      ? "None declared"
                      : "Not specified"}
                    {item.safety.is_packaged && item.safety.package_label_notes
                      ? ` · Label: ${item.safety.package_label_notes}`
                      : ""}
                  </p>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {(requests.length > 0 || allocations.length > 0) && (
        <section className="flex flex-col gap-4 border-t border-border pt-4">
          <h2 className="font-display text-xl font-bold tracking-tight">
            My requests &amp; reservations
          </h2>
          {requests.map((req) => (
            <div
              key={req.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-border-strong bg-bg-raised p-3 text-sm"
            >
              <div>
                <span className="font-mono font-semibold tabular-nums">
                  Request: {req.requested_quantity}
                </span>{" "}
                <span className="font-mono text-xs text-fg-muted">· status={req.status}</span>
              </div>
              {req.status === "pending" && (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => void handleCancelRequest(req.id)}
                >
                  Withdraw request
                </Button>
              )}
            </div>
          ))}

          {allocations.map((alloc) => {
            const detail = acceptedDetails[alloc.listing_id];
            return (
              <div
                key={alloc.id}
                className="flex flex-col gap-2 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4 text-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono font-semibold tabular-nums">
                      Allocated: {alloc.quantity} {detail?.unit ?? "kg"}
                    </span>{" "}
                    <span className="font-mono text-xs text-fg-muted">
                      · {alloc.status} · confirm before{" "}
                      {new Date(alloc.reservation_expires_at).toLocaleTimeString("en-IN", {
                        timeZone: "Asia/Kolkata",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}{" "}
                      IST
                    </span>
                  </div>
                  <div className="flex gap-2">
                    {alloc.status === "reserved" && (
                      <Button
                        size="sm"
                        onClick={() => void handleConfirmAllocation(alloc.id)}
                      >
                        Confirm pickup plan
                      </Button>
                    )}
                    {(alloc.status === "reserved" || alloc.status === "confirmed") && (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => void handleReleaseAllocation(alloc.id)}
                      >
                        Release
                      </Button>
                    )}
                    {alloc.status === "collected" && (
                      <Button
                        size="sm"
                        onClick={() => void handleConfirmDistributed(alloc.id)}
                      >
                        Confirm distributed
                      </Button>
                    )}
                  </div>
                </div>
                {detail?.exact_address && (
                  <p className="rounded-[2px] border border-leaf bg-bg-sunk px-3 py-2 font-mono text-xs text-fg">
                    Pickup address: {detail.exact_address}
                    {detail.contact_phone ? ` · Phone: ${detail.contact_phone}` : ""}
                  </p>
                )}
              </div>
            );
          })}
        </section>
      )}
      <DeliveryDispatchPanel
        role="ngo"
        confirmedAllocations={allocations.filter((a) => a.status === "confirmed")}
      />
    </div>
  );
}
