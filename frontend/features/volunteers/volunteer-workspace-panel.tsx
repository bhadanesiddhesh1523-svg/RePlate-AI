"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import { FoodJourney, type JourneyStep } from "@/components/rescue/food-journey";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/state-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import { ApiError, apiFetch } from "@/lib/api-client";
import type { DeliveryItem } from "@/features/deliveries/delivery-dispatch-panel";

interface VolunteerProfile {
  user_id: string;
  service_radius_km: number;
  has_vehicle: boolean;
  coarse_lat: number | null;
  coarse_lon: number | null;
  availability: Record<string, unknown>;
  verification_status: string;
}

interface GeocodeResp {
  geocoding_configured: boolean;
  lat: number | null;
  lon: number | null;
  public_lat: number | null;
  public_lon: number | null;
  display_name: string | null;
}

function buildVolunteerJourney(delivery: DeliveryItem): JourneyStep[] {
  const map = new Map(delivery.events.map((e) => [e.event_type, e.created_at]));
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
      actor: "Assigned",
      timestamp: fmt(map.get("assigned") ?? delivery.created_at),
      completed: true,
    },
    {
      stage: "Picked up",
      actor: delivery.pickup_area_label,
      timestamp: fmt(map.get("pickup_verified")),
      completed: map.has("pickup_verified"),
    },
    {
      stage: "Dropped",
      actor: delivery.dropoff_area_label,
      timestamp: fmt(map.get("dropoff_verified")),
      completed: map.has("dropoff_verified"),
    },
  ];
}

export function VolunteerWorkspacePanel() {
  const tEmpty = useTranslations("states.empty");
  const tErr = useTranslations("states.error");
  const tOk = useTranslations("states.success");
  const [profile, setProfile] = useState<VolunteerProfile | null>(null);
  const [tasks, setTasks] = useState<DeliveryItem[]>([]);
  const [serviceRadius, setServiceRadius] = useState("10");
  const [hasVehicle, setHasVehicle] = useState(false);
  const [availabilityNote, setAvailabilityNote] = useState("Evenings 18:00-22:00 IST");
  const [addressQuery, setAddressQuery] = useState("");
  const [coarseLat, setCoarseLat] = useState("");
  const [coarseLon, setCoarseLon] = useState("");
  const [locationConsent, setLocationConsent] = useState(false);
  const [handoverCode, setHandoverCode] = useState<Record<string, string>>({});

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const prof = await apiFetch<VolunteerProfile>("/api/v1/volunteers/me");
      setProfile(prof);
      setServiceRadius(String(prof.service_radius_km));
      setHasVehicle(prof.has_vehicle);
      setCoarseLat(prof.coarse_lat !== null ? String(prof.coarse_lat) : "");
      setCoarseLon(prof.coarse_lon !== null ? String(prof.coarse_lon) : "");
      if (typeof prof.availability?.window === "string") {
        setAvailabilityNote(prof.availability.window);
      }
      if (prof.verification_status === "approved") {
        const myTasks = await apiFetch<DeliveryItem[]>("/api/v1/volunteers/tasks");
        setTasks(myTasks);
      } else {
        setTasks([]);
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setProfile(null);
        setTasks([]);
      } else {
        setError(err instanceof Error ? err.message : tErr("saveVolunteerDesc"));
      }
    } finally {
      setLoading(false);
    }
  }, [tErr]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleGeocode = async () => {
    if (!addressQuery.trim()) return;
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<GeocodeResp>("/api/v1/geo/geocode", {
        method: "POST",
        body: JSON.stringify({ query: addressQuery }),
      });
      if (!res.geocoding_configured || res.public_lat === null || res.public_lon === null) {
        setNotice(
          "Geocoding provider is not configured or returned no match. Enter coarse coordinates manually."
        );
        return;
      }
      setCoarseLat(String(res.public_lat));
      setCoarseLon(String(res.public_lon));
      setNotice(tOk("geocodeResolved", { area: res.display_name ?? "" }));
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("geocodeDesc"));
    }
  };

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const saved = await apiFetch<VolunteerProfile>("/api/v1/volunteers/me", {
        method: "PUT",
        body: JSON.stringify({
          service_radius_km: Number(serviceRadius),
          has_vehicle: hasVehicle,
          coarse_lat: coarseLat ? Number(coarseLat) : null,
          coarse_lon: coarseLon ? Number(coarseLon) : null,
          location_consent: locationConsent,
          availability: { window: availabilityNote },
        }),
      });
      setProfile(saved);
      setNotice(tOk("volunteerSaved"));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("saveVolunteerDesc"));
    }
  };

  const handleStep = async (deliveryId: string, action: "accept" | "arrive" | "in-transit") => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/deliveries/${deliveryId}/${action}`, { method: "POST" });
      setNotice(tOk("deliveryStepUpdated", { action }));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("updateDeliveryStepDesc"));
    }
  };

  const handleVerify = async (deliveryId: string, stage: "pickup" | "dropoff") => {
    const raw = (handoverCode[deliveryId] ?? "").trim();
    if (!raw) {
      setError(tErr("missingHandoverCode"));
      return;
    }
    setError(null);
    setNotice(null);
    const isOtp = /^\d{6}$/.test(raw);
    try {
      await apiFetch(`/api/v1/deliveries/${deliveryId}/verify-${stage}`, {
        method: "POST",
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify(isOtp ? { otp_code: raw } : { qr_token: raw }),
      });
      setNotice(tOk(stage === "pickup" ? "pickupVerified" : "dropoffVerified"));
      setHandoverCode((prev) => ({ ...prev, [deliveryId]: "" }));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("verifyHandoverDesc"));
    }
  };

  if (loading) return <LoadingState label="Loading volunteer workspace..." />;

  return (
    <div className="flex flex-col gap-6">
      <section className="rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
          <h1 className="font-display text-2xl font-bold tracking-tight">
            Volunteer profile &amp; tasks
          </h1>
          <StatusBadge
            variant={profile?.verification_status === "approved" ? "confirmed" : "tight"}
            label={profile ? profile.verification_status : "Not registered"}
          />
        </div>

        {error && (
          <div className="mt-4">
            <ErrorState title="Volunteer action failed." description={error} />
          </div>
        )}
        {notice && (
          <p className="mt-4 rounded-[2px] border border-leaf bg-bg-sunk px-3 py-2 text-sm text-fg">
            {notice}
          </p>
        )}

        <form onSubmit={handleSaveProfile} className="mt-4 grid gap-4 md:grid-cols-2">
          <Input
            label="Service radius (km)"
            type="number"
            min="1"
            max="100"
            required
            value={serviceRadius}
            onChange={(e) => setServiceRadius(e.target.value)}
          />
          <Input
            label="Availability window"
            value={availabilityNote}
            onChange={(e) => setAvailabilityNote(e.target.value)}
          />
          <div className="flex items-end gap-2 md:col-span-2">
            <div className="flex-1">
              <Input
                label="Coarse area lookup (optional)"
                value={addressQuery}
                onChange={(e) => setAddressQuery(e.target.value)}
                placeholder="e.g. Panchavati, Nashik"
              />
            </div>
            <Button type="button" variant="secondary" onClick={() => void handleGeocode()}>
              Lookup coordinates
            </Button>
          </div>
          <Input
            label="Coarse latitude"
            type="number"
            step="0.01"
            value={coarseLat}
            onChange={(e) => setCoarseLat(e.target.value)}
          />
          <Input
            label="Coarse longitude"
            type="number"
            step="0.01"
            value={coarseLon}
            onChange={(e) => setCoarseLon(e.target.value)}
          />
          <label className="flex items-start gap-2 text-sm">
            <input
              type="checkbox"
              checked={hasVehicle}
              onChange={(e) => setHasVehicle(e.target.checked)}
              className="mt-1 h-5 w-5"
            />
            <span>I have a vehicle for surplus transport.</span>
          </label>
          <label className="flex items-start gap-2 text-sm">
            <input
              type="checkbox"
              checked={locationConsent}
              onChange={(e) => setLocationConsent(e.target.checked)}
              className="mt-1 h-5 w-5"
            />
            <span>I consent to storing my coarse (~1 km) operating coordinates.</span>
          </label>
          <div className="md:col-span-2 flex justify-end">
            <Button type="submit">Save volunteer profile</Button>
          </div>
        </form>
      </section>

      <section className="flex flex-col gap-4">
        <h2 className="font-display text-xl font-bold tracking-tight">Assigned tasks</h2>
        {profile?.verification_status !== "approved" ? (
          <EmptyState
            title="Admin approval pending."
            description="Your volunteer profile must be approved by an admin before pickup tasks can be assigned."
          />
        ) : tasks.length === 0 ? (
          <EmptyState
            title={tEmpty("volunteerNoTasksTitle")}
            description={tEmpty("volunteerNoTasksDesc")}
          />
        ) : (
          tasks.map((task) => (
            <div
              key={task.id}
              className="flex flex-col gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono text-xs text-fg-muted">{task.ticket_code}</span>
                  <h3 className="font-display text-lg font-bold">{task.listing_title}</h3>
                </div>
                <StatusBadge
                  variant={task.status === "completed" ? "confirmed" : "tight"}
                  label={task.status}
                />
              </div>

              <div className="grid gap-2 rounded-[2px] border border-border bg-bg-sunk p-3 font-mono text-xs md:grid-cols-2">
                <div>
                  <p className="uppercase text-fg-muted">Pickup address</p>
                  <p className="text-fg">{task.pickup_exact_address ?? task.pickup_area_label}</p>
                </div>
                <div>
                  <p className="uppercase text-fg-muted">Drop-off address</p>
                  <p className="text-fg">{task.dropoff_exact_address ?? task.dropoff_area_label}</p>
                </div>
              </div>

              <FoodJourney steps={buildVolunteerJourney(task)} />

              <div className="flex flex-wrap items-center gap-2 border-t border-border pt-3">
                {task.status === "assigned" && (
                  <Button size="sm" onClick={() => void handleStep(task.id, "accept")}>
                    Accept task
                  </Button>
                )}
                {task.status === "accepted_by_volunteer" && (
                  <Button size="sm" onClick={() => void handleStep(task.id, "arrive")}>
                    Mark arrived at pickup
                  </Button>
                )}
                {task.status === "pickup_arrived" && (
                  <>
                    <input
                      type="text"
                      aria-label="Pickup 6-digit OTP or QR token"
                      placeholder="6-digit OTP or QR token"
                      value={handoverCode[task.id] ?? ""}
                      onChange={(e) =>
                        setHandoverCode((prev) => ({ ...prev, [task.id]: e.target.value }))
                      }
                      className="min-h-11 rounded-[6px] border border-border-strong bg-bg px-3 font-mono text-sm"
                    />
                    <Button size="sm" onClick={() => void handleVerify(task.id, "pickup")}>
                      Verify pickup
                    </Button>
                  </>
                )}
                {task.status === "pickup_verified" && (
                  <Button size="sm" onClick={() => void handleStep(task.id, "in-transit")}>
                    Mark in transit
                  </Button>
                )}
                {task.status === "in_transit" && (
                  <>
                    <input
                      type="text"
                      aria-label="Drop-off 6-digit OTP or QR token"
                      placeholder="6-digit OTP or QR token"
                      value={handoverCode[task.id] ?? ""}
                      onChange={(e) =>
                        setHandoverCode((prev) => ({ ...prev, [task.id]: e.target.value }))
                      }
                      className="min-h-11 rounded-[6px] border border-border-strong bg-bg px-3 font-mono text-sm"
                    />
                    <Button size="sm" onClick={() => void handleVerify(task.id, "dropoff")}>
                      Verify drop-off
                    </Button>
                  </>
                )}
              </div>
            </div>
          ))
        )}
      </section>
    </div>
  );
}
