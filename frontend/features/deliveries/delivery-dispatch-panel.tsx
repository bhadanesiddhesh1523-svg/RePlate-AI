"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { FoodJourney, type JourneyStep } from "@/components/rescue/food-journey";
import { HandoverStub } from "@/components/rescue/handover-stub";
import { Button } from "@/components/ui/button";
import { ErrorState, LoadingState } from "@/components/ui/state-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiFetch } from "@/lib/api-client";

interface DeliveryEventItem {
  id: string;
  event_type: string;
  actor_id: string | null;
  note: string | null;
  created_at: string;
}

export interface DeliveryItem {
  id: string;
  allocation_id: string;
  listing_id: string;
  ticket_code: string;
  listing_title: string;
  collector_type: string;
  volunteer_id: string | null;
  status: string;
  pickup_area_label: string;
  dropoff_area_label: string;
  pickup_exact_address: string | null;
  dropoff_exact_address: string | null;
  events: DeliveryEventItem[];
  created_at: string;
}

interface AvailableVolunteer {
  user_id: string;
  display_name: string;
  service_radius_km: number;
  has_vehicle: boolean;
}

interface HandoverStubData {
  delivery_id: string;
  stage: "pickup" | "dropoff";
  ticket_code: string;
  otp_code: string;
  qr_token: string;
  counterparty_label: string;
  expires_at: string;
}

export interface ConfirmedAllocationSummary {
  id: string;
  listing_id: string;
  quantity: number;
  status: string;
}

function buildJourneySteps(delivery: DeliveryItem): JourneyStep[] {
  const eventsByType = new Map(delivery.events.map((e) => [e.event_type, e.created_at]));
  const fmt = (iso?: string) =>
    iso
      ? new Date(iso).toLocaleTimeString("en-IN", {
          timeZone: "Asia/Kolkata",
          hour: "2-digit",
          minute: "2-digit",
        }) + " IST"
      : "Pending";

  return [
    {
      stage: "Allocated",
      actor: delivery.collector_type,
      timestamp: fmt(eventsByType.get("assigned") ?? delivery.created_at),
      completed: true,
    },
    {
      stage: "Picked up",
      actor: delivery.pickup_area_label,
      timestamp: fmt(eventsByType.get("pickup_verified")),
      completed: eventsByType.has("pickup_verified"),
    },
    {
      stage: "Dropped",
      actor: delivery.dropoff_area_label,
      timestamp: fmt(eventsByType.get("dropoff_verified")),
      completed: eventsByType.has("dropoff_verified"),
    },
  ];
}

export function DeliveryDispatchPanel({
  role,
  confirmedAllocations = [],
}: {
  role: "donor" | "ngo";
  confirmedAllocations?: ConfirmedAllocationSummary[];
}) {
  const tEmpty = useTranslations("states.empty");
  const tErr = useTranslations("states.error");
  const tOk = useTranslations("states.success");
  const [deliveries, setDeliveries] = useState<DeliveryItem[]>([]);
  const [volunteers, setVolunteers] = useState<AvailableVolunteer[]>([]);
  const [selectedVol, setSelectedVol] = useState<Record<string, string>>({});
  const [activeStub, setActiveStub] = useState<HandoverStubData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const delivs = await apiFetch<DeliveryItem[]>("/api/v1/deliveries");
      setDeliveries(delivs);
      if (role === "ngo") {
        const vols = await apiFetch<AvailableVolunteer[]>("/api/v1/volunteers/available");
        setVolunteers(vols);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("loadDeliveriesDesc"));
    } finally {
      setLoading(false);
    }
  }, [role, tErr]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreateDelivery = async (allocationId: string) => {
    setError(null);
    setNotice(null);
    const hasSelection = Object.prototype.hasOwnProperty.call(selectedVol, allocationId);
    const volunteerId = hasSelection
      ? selectedVol[allocationId] || null
      : volunteers[0]?.user_id ?? null;
    try {
      await apiFetch("/api/v1/deliveries", {
        method: "POST",
        body: JSON.stringify({
          allocation_id: allocationId,
          collector_type: volunteerId ? "volunteer" : "ngo_staff",
          volunteer_id: volunteerId,
        }),
      });
      setNotice(tOk("deliveryAssigned"));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("createDeliveryDesc"));
    }
  };

  const handleReassign = async (deliveryId: string) => {
    const volunteerId = selectedVol[deliveryId];
    if (!volunteerId) {
      setError(tErr("reassignDeliveryDesc"));
      return;
    }
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/deliveries/${deliveryId}/reassign`, {
        method: "POST",
        body: JSON.stringify({ volunteer_id: volunteerId, reason: "Reassigned by NGO" }),
      });
      setNotice(tOk("volunteerReassigned"));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("reassignDeliveryDesc"));
    }
  };

  const handleShowStub = async (deliveryId: string, stage: "pickup" | "dropoff") => {
    setError(null);
    try {
      const stub = await apiFetch<HandoverStubData>(
        `/api/v1/deliveries/${deliveryId}/handover-token?stage=${stage}`
      );
      setActiveStub(stub);
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("issueStubDesc"));
    }
  };

  const handleCancelDelivery = async (deliveryId: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/deliveries/${deliveryId}/cancel`, {
        method: "POST",
        body: JSON.stringify({ reason: "Cancelled by organization staff" }),
      });
      setNotice(tOk("deliveryCancelled"));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("cancelDeliveryDesc"));
    }
  };

  if (loading) return <LoadingState label="Loading delivery dispatch..." />;

  const activeAllocationIds = new Set(
    deliveries
      .filter((d) => !["cancelled", "failed"].includes(d.status))
      .map((d) => d.allocation_id)
  );
  const unassignedConfirmed = confirmedAllocations.filter(
    (a) => a.status === "confirmed" && !activeAllocationIds.has(a.id)
  );

  return (
    <section className="flex flex-col gap-4 border-t border-border pt-4">
      <h2 className="font-display text-xl font-bold tracking-tight">
        Deliveries &amp; handover verification
      </h2>

      {error && <ErrorState title="Delivery action failed." description={error} />}
      {notice && (
        <p className="rounded-[2px] border border-leaf bg-bg-raised px-3 py-2 text-sm text-fg">
          {notice}
        </p>
      )}

      {role === "ngo" && unassignedConfirmed.length > 0 && (
        <div className="flex flex-col gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-sunk p-4">
          <p className="font-mono text-xs uppercase text-fg-muted">
            Confirmed allocations ready for volunteer dispatch
          </p>
          {unassignedConfirmed.map((alloc) => (
            <div
              key={alloc.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-border bg-bg-raised p-3 text-sm"
            >
              <span className="font-mono font-semibold tabular-nums">
                Confirmed quantity: {alloc.quantity}
              </span>
              <div className="flex flex-wrap items-center gap-2">
                {volunteers.length > 0 && (
                  <select
                    aria-label="Select approved volunteer"
                    value={selectedVol[alloc.id] ?? volunteers[0].user_id}
                    onChange={(e) =>
                      setSelectedVol((prev) => ({ ...prev, [alloc.id]: e.target.value }))
                    }
                    className="min-h-11 rounded-[6px] border border-border-strong bg-bg px-2 text-sm"
                  >
                    <option value="">NGO staff (self-pickup)</option>
                    {volunteers.map((v) => (
                      <option key={v.user_id} value={v.user_id}>
                        {v.display_name} ({v.service_radius_km} km
                        {v.has_vehicle ? ", vehicle" : ""})
                      </option>
                    ))}
                  </select>
                )}
                <Button size="sm" onClick={() => void handleCreateDelivery(alloc.id)}>
                  {((Object.prototype.hasOwnProperty.call(selectedVol, alloc.id)
                    ? selectedVol[alloc.id]
                    : volunteers[0]?.user_id) ?? "")
                    ? "Assign volunteer"
                    : "Dispatch as NGO staff"}
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}

      {activeStub && (
        <HandoverStub
          stage={activeStub.stage}
          code={activeStub.otp_code}
          ticketCode={activeStub.ticket_code}
          counterpartyLabel={`${activeStub.counterparty_label} · QR: ${activeStub.qr_token}`}
          expiresAtLabel={`Expires ${new Date(activeStub.expires_at).toLocaleTimeString("en-IN", {
            timeZone: "Asia/Kolkata",
            hour: "2-digit",
            minute: "2-digit",
          })} IST`}
        />
      )}

      {deliveries.length === 0 ? (
        <p className="text-sm text-fg-muted">{tEmpty("deliveriesDesc")}</p>
      ) : (
        <div className="flex flex-col gap-4">
          {deliveries.map((d) => (
            <div
              key={d.id}
              className="flex flex-col gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono text-xs text-fg-muted">{d.ticket_code}</span>
                  <h3 className="font-display text-lg font-bold">{d.listing_title}</h3>
                </div>
                <StatusBadge
                  variant={d.status === "completed" ? "confirmed" : "open"}
                  label={d.status}
                />
              </div>

              <FoodJourney steps={buildJourneySteps(d)} />

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
                <div className="flex flex-wrap gap-2">
                  {role === "donor" &&
                    ["assigned", "accepted_by_volunteer", "pickup_arrived"].includes(d.status) && (
                      <Button
                        size="sm"
                        onClick={() => void handleShowStub(d.id, "pickup")}
                      >
                        Show pickup handover stub
                      </Button>
                    )}
                  {role === "ngo" && ["pickup_verified", "in_transit"].includes(d.status) && (
                    <Button
                      size="sm"
                      onClick={() => void handleShowStub(d.id, "dropoff")}
                    >
                      Show drop-off handover stub
                    </Button>
                  )}
                </div>

                {role === "ngo" &&
                  ["assigned", "accepted_by_volunteer"].includes(d.status) &&
                  volunteers.length > 0 && (
                    <div className="flex flex-wrap items-center gap-2">
                      <select
                        aria-label="Reassign volunteer"
                        value={selectedVol[d.id] ?? volunteers[0].user_id}
                        onChange={(e) =>
                          setSelectedVol((prev) => ({ ...prev, [d.id]: e.target.value }))
                        }
                        className="min-h-11 rounded-[6px] border border-border-strong bg-bg px-2 text-sm"
                      >
                        <option value="">NGO staff (self-pickup)</option>
                    {volunteers.map((v) => (
                          <option key={v.user_id} value={v.user_id}>
                            {v.display_name}
                          </option>
                        ))}
                      </select>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => void handleReassign(d.id)}
                      >
                        Reassign
                      </Button>
                    </div>
                  )}

                {!["completed", "cancelled", "failed"].includes(d.status) && (
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() => void handleCancelDelivery(d.id)}
                  >
                    Cancel delivery
                  </Button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
