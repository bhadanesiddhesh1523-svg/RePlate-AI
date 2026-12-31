"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/state-notice";
import { StatusBadge, type StatusBadgeVariant } from "@/components/ui/status-badge";
import { apiFetch } from "@/lib/api-client";

interface OrgItem {
  id: string;
  type: "donor" | "ngo";
  donor_kind: string | null;
  legal_name: string;
  display_name: string;
  city: string;
  state: string;
  verification_status: string;
}

function mapStatusVariant(status: string): StatusBadgeVariant {
  if (status === "approved") return "confirmed";
  if (status === "submitted") return "tight";
  if (status === "rejected" || status === "suspended") return "critical";
  return "draft";
}

export function OrgOnboardingPanel() {
  const tEmpty = useTranslations("states.empty");
  const tErr = useTranslations("states.error");
  const [orgs, setOrgs] = useState<OrgItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [type, setType] = useState<"donor" | "ngo">("ngo");
  const [donorKind, setDonorKind] = useState("restaurant");
  const [legalName, setLegalName] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [addressLine, setAddressLine] = useState("");
  const [city, setCity] = useState("Nashik");
  const [stateName, setStateName] = useState("Maharashtra");
  const [postalCode, setPostalCode] = useState("422001");
  const [latInput, setLatInput] = useState("");
  const [lonInput, setLonInput] = useState("");
  const [locationConsent, setLocationConsent] = useState(false);
  const [geoMessage, setGeoMessage] = useState<string | null>(null);

  const loadOrgs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<OrgItem[]>("/api/v1/organizations/me");
      setOrgs(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("loadOrgsDesc"));
    } finally {
      setLoading(false);
    }
  }, [tErr]);

  useEffect(() => {
    void loadOrgs();
  }, [loadOrgs]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await apiFetch("/api/v1/organizations", {
        method: "POST",
        body: JSON.stringify({
          type,
          donor_kind: type === "donor" ? donorKind : null,
          legal_name: legalName,
          display_name: displayName,
          address_line: addressLine,
          city,
          state: stateName,
          postal_code: postalCode,
          lat: latInput ? Number(latInput) : null,
          lon: lonInput ? Number(lonInput) : null,
          location_consent: locationConsent,
        }),
      });
      setLegalName("");
      setDisplayName("");
      setAddressLine("");
      setLatInput("");
      setLonInput("");
      setLocationConsent(false);
      setGeoMessage(null);
      await loadOrgs();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("createOrgDesc"));
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegisterSampleDoc = async (orgId: string) => {
    setError(null);
    try {
      await apiFetch(`/api/v1/organizations/${orgId}/verification-documents`, {
        method: "POST",
        body: JSON.stringify({
          document_type: "registration_certificate",
          content_type: "application/pdf",
          size_bytes: 1024,
        }),
      });
      await apiFetch(`/api/v1/organizations/${orgId}/submit-verification`, {
        method: "POST",
      });
      await loadOrgs();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("submitVerificationDesc"));
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3">
        <h2 className="font-display text-xl font-bold tracking-tight">
          Your organizations
        </h2>
        {loading && <LoadingState label="Loading organizations..." />}
        {!loading && error && (
          <ErrorState
            title="Organization data unavailable."
            description={error}
            onRetry={() => void loadOrgs()}
          />
        )}
        {!loading && !error && orgs.length === 0 && (
          <EmptyState
            title={tEmpty("orgsTitle")}
            description={tEmpty("orgsDesc")}
          />
        )}
        {!loading &&
          orgs.map((org) => (
            <div
              key={org.id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
            >
              <div className="flex flex-col gap-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs uppercase text-fg-muted">
                    {org.type}
                  </span>
                  <StatusBadge
                    variant={mapStatusVariant(org.verification_status)}
                    label={org.verification_status}
                  />
                </div>
                <p className="font-display text-lg font-bold">{org.display_name}</p>
                <p className="text-xs text-fg-muted">
                  {org.legal_name} · {org.city}, {org.state}
                </p>
                {org.type === "ngo" && org.verification_status !== "approved" && (
                  <p className="text-xs font-medium text-[var(--danger-text)]">
                    Unverified NGOs cannot request surplus food until approved by an admin.
                  </p>
                )}
              </div>
              {org.verification_status === "draft" && (
                <Button size="sm" onClick={() => void handleRegisterSampleDoc(org.id)}>
                  Attach document &amp; submit
                </Button>
              )}
            </div>
          ))}
      </section>

      <section className="rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-5">
        <h2 className="font-display text-xl font-bold tracking-tight">
          Register an organization
        </h2>
        <form onSubmit={handleCreate} className="mt-4 grid gap-4 md:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="org-type" className="text-sm font-medium text-fg">
              Organization type
            </label>
            <select
              id="org-type"
              value={type}
              onChange={(e) => setType(e.target.value as "donor" | "ngo")}
              className="min-h-11 rounded-[6px] border-[1.5px] border-border-strong bg-bg-raised px-3 text-base text-fg"
            >
              <option value="ngo">NGO (recipient)</option>
              <option value="donor">Donor (kitchen / caterer)</option>
            </select>
          </div>

          {type === "donor" && (
            <div className="flex flex-col gap-1.5">
              <label htmlFor="donor-kind" className="text-sm font-medium text-fg">
                Donor kind
              </label>
              <select
                id="donor-kind"
                value={donorKind}
                onChange={(e) => setDonorKind(e.target.value)}
                className="min-h-11 rounded-[6px] border-[1.5px] border-border-strong bg-bg-raised px-3 text-base text-fg"
              >
                <option value="restaurant">Restaurant</option>
                <option value="hotel">Hotel</option>
                <option value="canteen">Canteen</option>
                <option value="caterer">Caterer</option>
                <option value="event">Event organizer</option>
              </select>
            </div>
          )}

          <Input
            label="Legal name"
            required
            value={legalName}
            onChange={(e) => setLegalName(e.target.value)}
          />
          <Input
            label="Display name"
            required
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
          />
          <Input
            label="Address line"
            required
            value={addressLine}
            onChange={(e) => setAddressLine(e.target.value)}
          />
          <Input
            label="City"
            required
            value={city}
            onChange={(e) => setCity(e.target.value)}
          />
          <Input
            label="State"
            required
            value={stateName}
            onChange={(e) => setStateName(e.target.value)}
          />
          <Input
            label="Postal code"
            required
            value={postalCode}
            onChange={(e) => setPostalCode(e.target.value)}
          />
          <div className="md:col-span-2 flex flex-wrap items-end gap-2">
            <Button
              type="button"
              variant="secondary"
              onClick={async () => {
                setGeoMessage(null);
                try {
                  const res = await apiFetch<{
                    geocoding_configured: boolean;
                    lat: number | null;
                    lon: number | null;
                  }>("/api/v1/geo/geocode", {
                    method: "POST",
                    body: JSON.stringify({
                      query: `${addressLine}, ${city}, ${stateName}, ${postalCode}`,
                    }),
                  });
                  if (!res.geocoding_configured || res.lat === null || res.lon === null) {
                    setGeoMessage(
                      "Geocoding is not configured or returned no result. Enter coordinates manually if needed."
                    );
                    return;
                  }
                  setLatInput(String(res.lat));
                  setLonInput(String(res.lon));
                  setGeoMessage("Coordinates filled from address lookup.");
                } catch {
                  setGeoMessage("Address lookup failed; enter coordinates manually.");
                }
              }}
            >
              Lookup coordinates
            </Button>
            {geoMessage && <p className="text-xs text-fg-muted">{geoMessage}</p>}
          </div>
          <Input
            label="Latitude (optional)"
            type="number"
            step="0.0001"
            value={latInput}
            onChange={(e) => setLatInput(e.target.value)}
          />
          <Input
            label="Longitude (optional)"
            type="number"
            step="0.0001"
            value={lonInput}
            onChange={(e) => setLonInput(e.target.value)}
          />
          <label className="md:col-span-2 flex items-start gap-2 text-sm">
            <input
              type="checkbox"
              checked={locationConsent}
              onChange={(e) => setLocationConsent(e.target.checked)}
              className="mt-1 h-5 w-5"
            />
            <span>
              I consent to storing organization coordinates. Public discovery shows ~1 km rounded
              coordinates only; exact addresses appear only after acceptance or assignment.
            </span>
          </label>

          <div className="md:col-span-2 flex justify-end">
            <Button type="submit" disabled={submitting}>
              {submitting ? "Saving..." : "Create organization"}
            </Button>
          </div>
        </form>
      </section>
    </div>
  );
}
