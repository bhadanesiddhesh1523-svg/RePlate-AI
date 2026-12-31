"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { QuantityLedger } from "@/components/rescue/quantity-ledger";
import { RescueTicket } from "@/components/rescue/rescue-ticket";
import type { UrgencyLevel } from "@/components/rescue/rescue-clock";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/state-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiFetch } from "@/lib/api-client";
import { DeliveryDispatchPanel } from "@/features/deliveries/delivery-dispatch-panel";
import { ListingForm, type DonationRecord } from "./listing-form";

interface OrgSummary {
  id: string;
  type: "donor" | "ngo";
  display_name: string;
  verification_status: string;
}

interface DonorDonation extends DonationRecord {
  donor_name: string;
  fulfilment_status: string;
  urgency_level: UrgencyLevel;
  area_label: string;
  server_time: string;
}

interface RequestItem {
  id: string;
  listing_id: string;
  ngo_org_id: string;
  requested_quantity: number;
  status: string;
  message: string | null;
  created_at: string;
}

interface AllocationItem {
  id: string;
  listing_id: string;
  ngo_org_id: string;
  request_id: string;
  quantity: number;
  status: string;
  reservation_expires_at: string;
}

export function DonorListingsPanel() {
  const tEmpty = useTranslations("states.empty");
  const tErr = useTranslations("states.error");
  const tOk = useTranslations("states.success");
  const [donorOrg, setDonorOrg] = useState<OrgSummary | null>(null);
  const [listings, setListings] = useState<DonorDonation[]>([]);
  const [requests, setRequests] = useState<RequestItem[]>([]);
  const [allocations, setAllocations] = useState<AllocationItem[]>([]);
  const [editing, setEditing] = useState<DonorDonation | null>(null);
  const [grantQuantities, setGrantQuantities] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const orgs = await apiFetch<OrgSummary[]>("/api/v1/organizations/me");
      const approvedDonor = orgs.find(
        (org) => org.type === "donor" && org.verification_status === "approved"
      );
      setDonorOrg(approvedDonor ?? null);
      if (!approvedDonor) {
        setListings([]);
        setRequests([]);
        setAllocations([]);
        return;
      }
      const [allListings, reqs, allocs] = await Promise.all([
        apiFetch<DonorDonation[]>(
          `/api/v1/donations?donor_org_id=${approvedDonor.id}&status=`
        ),
        apiFetch<RequestItem[]>("/api/v1/requests"),
        apiFetch<AllocationItem[]>("/api/v1/allocations"),
      ]);
      setListings(allListings);
      setRequests(reqs);
      setAllocations(allocs);
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("loadListingsDesc"));
    } finally {
      setLoading(false);
    }
  }, [tErr]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handlePublish = async (id: string) => {
    setError(null);
    setNotice(null);
    try {
      const pub = await apiFetch<DonorDonation>(`/api/v1/donations/${id}/publish`, {
        method: "POST",
      });
      setNotice(tOk("listingPublished", { ticketCode: pub.ticket_code }));
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("publishListingDesc"));
    }
  };

  const handleListingTransition = async (id: string, action: "close" | "cancel") => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/donations/${id}/${action}`, {
        method: "POST",
        body: JSON.stringify({
          reason: action === "cancel" ? "Cancelled by donor staff" : "Closed by donor staff",
        }),
      });
      setNotice(tOk(action === "cancel" ? "listingCancelled" : "listingClosed"));
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("transitionListingDesc"));
    }
  };

  const handleAcceptRequest = async (req: RequestItem) => {
    setError(null);
    setNotice(null);
    const rawQty = grantQuantities[req.id];
    const parsedQty = rawQty ? Number(rawQty) : req.requested_quantity;
    try {
      await apiFetch(`/api/v1/requests/${req.id}/accept`, {
        method: "POST",
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({ allocated_quantity: parsedQty }),
      });
      setNotice(tOk("allocationReserved"));
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("acceptRequestDesc"));
    }
  };

  const handleDeclineRequest = async (requestId: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/requests/${requestId}/decline`, {
        method: "POST",
        body: JSON.stringify({ reason: "Declined by donor" }),
      });
      setNotice(tOk("requestDeclined"));
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("declineRequestDesc"));
    }
  };

  const handleReleaseAllocation = async (allocId: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/allocations/${allocId}/release`, {
        method: "POST",
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({ reason: "Released by donor staff" }),
      });
      setNotice(tOk("allocationReleased"));
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("releaseAllocationDesc"));
    }
  };

  if (loading) return <LoadingState label="Loading donor workspace..." />;

  if (!donorOrg) {
    return (
      <div className="flex flex-col gap-4">
        <EmptyState
          title="Approved donor organization required."
          description="Register your restaurant, hotel, canteen, or caterer organization and complete admin approval before creating listings."
        />
        <div>
          <Link
            href="/dashboard?role=donor&tab=org"
            className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-border-strong bg-turmeric px-4 text-sm font-semibold text-ink"
          >
            Open organization onboarding
          </Link>
        </div>
      </div>
    );
  }

  const postedTotal = listings.reduce((sum, l) => sum + Number(l.quantity_total), 0);
  const requestedTotal = requests
    .filter((r) => r.status === "pending")
    .reduce((sum, r) => sum + Number(r.requested_quantity), 0);
  const allocatedTotal = allocations
    .filter((a) => ["reserved", "confirmed", "collected", "distributed"].includes(a.status))
    .reduce((sum, a) => sum + Number(a.quantity), 0);
  const collectedTotal = allocations
    .filter((a) => ["collected", "distributed"].includes(a.status))
    .reduce((sum, a) => sum + Number(a.quantity), 0);
  const distributedTotal = allocations
    .filter((a) => a.status === "distributed")
    .reduce((sum, a) => sum + Number(a.quantity), 0);
  const hasDistributed = allocations.some((a) => a.status === "distributed");
  const uniqueUnits = Array.from(new Set(listings.map((l) => l.unit)));
  const ledgerUnit = uniqueUnits.length === 1 ? uniqueUnits[0] : uniqueUnits.length === 0 ? "kg" : "mixed";

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="font-display text-2xl font-bold tracking-tight">
            {donorOrg.display_name} — Surplus Dispatch
          </h1>
          <StatusBadge variant="confirmed" label="Approved donor" />
        </div>
        <QuantityLedger
          posted={postedTotal}
          requested={requestedTotal}
          allocated={allocatedTotal}
          collected={collectedTotal}
          distributed={hasDistributed ? distributedTotal : undefined}
          unit={ledgerUnit}
        />
        {uniqueUnits.length > 1 && (
          <p className="text-xs text-fg-muted">
            Note: listings use multiple units ({uniqueUnits.join(", ")}). Check individual
            tickets for exact unit quantities.
          </p>
        )}
      </div>

      {error && <ErrorState title="Action could not be completed." description={error} />}
      {notice && (
        <p className="rounded-[2px] border border-leaf bg-bg-raised px-3 py-2 text-sm text-fg">
          {notice}
        </p>
      )}

      <ListingForm
        donorOrgId={donorOrg.id}
        editingListing={editing}
        onSaved={() => {
          setEditing(null);
          void loadAll();
        }}
        onCancelEdit={() => setEditing(null)}
      />

      <section className="flex flex-col gap-4">
        <h2 className="font-display text-xl font-bold tracking-tight">
          Your listings &amp; incoming requests
        </h2>
        {listings.length === 0 ? (
          <EmptyState
            title={tEmpty("donorListingsTitle")}
            description={tEmpty("donorListingsDesc")}
          />
        ) : (
          listings.map((item) => {
            const itemRequests = requests.filter((r) => r.listing_id === item.id);
            const itemAllocs = allocations.filter((a) => a.listing_id === item.id);
            return (
              <div key={item.id} className="flex flex-col gap-3">
                <RescueTicket
                  ticketCode={item.ticket_code}
                  donorName={item.donor_name}
                  title={item.title}
                  quantity={{ value: item.quantity_available, unit: item.unit }}
                  diet={
                    (["Veg", "Non-Veg", "Vegan", "Mixed"].includes(item.diet_type)
                      ? item.diet_type
                      : "Mixed") as "Veg" | "Non-Veg" | "Vegan" | "Mixed"
                  }
                  urgencyLevel={item.urgency_level}
                  windowStartsAt={item.pickup_start_at}
                  windowEndsAt={item.pickup_end_at}
                  serverTime={item.server_time}
                  areaLabel={`${item.fulfilment_status} · ${item.area_label}`}
                  status={{
                    variant:
                      item.lifecycle_status === "published"
                        ? "open"
                        : item.lifecycle_status === "draft"
                        ? "draft"
                        : "closed",
                    label: item.lifecycle_status,
                  }}
                  actions={
                    <div className="flex flex-wrap gap-2">
                      {(item.lifecycle_status === "draft" ||
                        item.lifecycle_status === "published") && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => setEditing(item)}
                        >
                          Edit
                        </Button>
                      )}
                      {item.lifecycle_status === "draft" && (
                        <Button size="sm" onClick={() => void handlePublish(item.id)}>
                          Publish
                        </Button>
                      )}
                      {item.lifecycle_status === "published" && (
                        <>
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => void handleListingTransition(item.id, "close")}
                          >
                            Close
                          </Button>
                          <Button
                            size="sm"
                            variant="danger"
                            onClick={() => void handleListingTransition(item.id, "cancel")}
                          >
                            Cancel
                          </Button>
                        </>
                      )}
                    </div>
                  }
                />

                {itemRequests.length > 0 && (
                  <div className="rounded-[2px] border border-border-strong bg-bg-sunk p-3">
                    <p className="font-mono text-xs uppercase text-fg-muted">
                      NGO requests ({itemRequests.length})
                    </p>
                    <div className="mt-2 flex flex-col gap-2">
                      {itemRequests.map((req) => (
                        <div
                          key={req.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-border bg-bg-raised p-2.5 text-sm"
                        >
                          <div>
                            <span className="font-mono font-semibold tabular-nums">
                              Requested: {req.requested_quantity} {item.unit}
                            </span>{" "}
                            <span className="font-mono text-xs text-fg-muted">
                              · {req.status}
                            </span>
                            {req.message && (
                              <p className="text-xs text-fg-muted">{req.message}</p>
                            )}
                          </div>
                          {req.status === "pending" && item.lifecycle_status === "published" && (
                            <div className="flex flex-wrap items-center gap-2">
                              <input
                                type="number"
                                step="0.5"
                                min="0.5"
                                max={Math.min(req.requested_quantity, item.quantity_available)}
                                aria-label="Allocated quantity"
                                value={grantQuantities[req.id] ?? String(req.requested_quantity)}
                                onChange={(e) =>
                                  setGrantQuantities((prev) => ({
                                    ...prev,
                                    [req.id]: e.target.value,
                                  }))
                                }
                                className="min-h-11 w-24 rounded-[6px] border border-border-strong bg-bg px-2 font-mono text-sm"
                              />
                              <Button
                                size="sm"
                                onClick={() => void handleAcceptRequest(req)}
                              >
                                Accept
                              </Button>
                              <Button
                                size="sm"
                                variant="secondary"
                                onClick={() => void handleDeclineRequest(req.id)}
                              >
                                Decline
                              </Button>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {itemAllocs.length > 0 && (
                  <div className="rounded-[2px] border border-border-strong bg-bg-sunk p-3">
                    <p className="font-mono text-xs uppercase text-fg-muted">
                      Allocations ({itemAllocs.length})
                    </p>
                    <div className="mt-2 flex flex-col gap-2">
                      {itemAllocs.map((alloc) => (
                        <div
                          key={alloc.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-border bg-bg-raised p-2.5 text-sm"
                        >
                          <div>
                            <span className="font-mono font-semibold tabular-nums">
                              {alloc.quantity} {item.unit}
                            </span>{" "}
                            <span className="font-mono text-xs text-fg-muted">
                              · {alloc.status} · expires{" "}
                              {new Date(alloc.reservation_expires_at).toLocaleTimeString("en-IN", {
                                timeZone: "Asia/Kolkata",
                                hour: "2-digit",
                                minute: "2-digit",
                              })}{" "}
                              IST
                            </span>
                          </div>
                          {(alloc.status === "reserved" || alloc.status === "confirmed") && (
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => void handleReleaseAllocation(alloc.id)}
                            >
                              Release
                            </Button>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })
        )}
      </section>

      <DeliveryDispatchPanel role="donor" />
    </div>
  );
}
