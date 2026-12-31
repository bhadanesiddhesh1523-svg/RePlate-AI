"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/state-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import { ImpactAnalyticsPanel } from "@/features/analytics/impact-analytics-panel";
import { apiFetch } from "@/lib/api-client";

interface PendingOrg {
  id: string;
  type: string;
  legal_name: string;
  display_name: string;
  city: string;
  verification_status: string;
}

interface PendingVolunteer {
  user_id: string;
  service_radius_km: number;
  has_vehicle: boolean;
  verification_status: string;
}

interface ReviewQueue {
  organizations: PendingOrg[];
  volunteers: PendingVolunteer[];
}

interface AuditEntry {
  id: string;
  entity_type: string;
  entity_id: string;
  action: string;
  created_at: string;
}

interface IncidentItem {
  id: string;
  listing_id: string | null;
  category: string;
  description: string;
  status: string;
  created_at: string;
}

export function AdminReviewPanel() {
  const tEmpty = useTranslations("states.empty");
  const tErr = useTranslations("states.error");
  const tOk = useTranslations("states.success");
  const [queue, setQueue] = useState<ReviewQueue | null>(null);
  const [audits, setAudits] = useState<AuditEntry[]>([]);
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [stalledReqMin, setStalledReqMin] = useState("20");
  const [urgentMin, setUrgentMin] = useState("45");
  const [configMsg, setConfigMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [q, a, incs, cfg] = await Promise.all([
        apiFetch<ReviewQueue>("/api/v1/admin/review-queue"),
        apiFetch<AuditEntry[]>("/api/v1/admin/audit-logs?limit=20"),
        apiFetch<IncidentItem[]>("/api/v1/admin/incidents?limit=20"),
        apiFetch<{ value: Record<string, number> }>("/api/v1/admin/config/escalation_policy"),
      ]);
      setQueue(q);
      setAudits(a);
      setIncidents(incs);
      if (typeof cfg.value?.stalled_request_minutes === "number") {
        setStalledReqMin(String(cfg.value.stalled_request_minutes));
      }
      if (typeof cfg.value?.unclaimed_urgent_minutes === "number") {
        setUrgentMin(String(cfg.value.unclaimed_urgent_minutes));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("loadAdminDesc"));
    } finally {
      setLoading(false);
    }
  }, [tErr]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const decideOrg = async (orgId: string, action: "approve" | "reject") => {
    setError(null);
    try {
      await apiFetch(`/api/v1/admin/organizations/${orgId}/${action}`, {
        method: "POST",
        body: JSON.stringify({ note: `Admin ${action} via review queue` }),
      });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("adminDecisionDesc"));
    }
  };

  const decideVolunteer = async (userId: string, action: "approve" | "reject") => {
    setError(null);
    try {
      await apiFetch(`/api/v1/admin/volunteers/${userId}/${action}`, {
        method: "POST",
        body: JSON.stringify({ note: `Admin ${action} via review queue` }),
      });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("adminDecisionDesc"));
    }
  };

  const resolveIncident = async (incidentId: string, status: "resolved" | "dismissed") => {
    setError(null);
    try {
      await apiFetch(`/api/v1/admin/incidents/${incidentId}`, {
        method: "PATCH",
        body: JSON.stringify({
          status,
          resolution_note: `Admin marked ${status}`,
          listing_action: "none",
        }),
      });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("updateIncidentDesc"));
    }
  };

  const saveEscalationPolicy = async (e: FormEvent) => {
    e.preventDefault();
    setConfigMsg(null);
    setError(null);
    const stalled = Number(stalledReqMin);
    const urgent = Number(urgentMin);
    if (
      !Number.isInteger(stalled) ||
      stalled < 1 ||
      stalled > 1440 ||
      !Number.isInteger(urgent) ||
      urgent < 1 ||
      urgent > 1440
    ) {
      setError(tErr("saveEscalationDesc"));
      return;
    }
    try {
      await apiFetch("/api/v1/admin/config/escalation_policy", {
        method: "PUT",
        body: JSON.stringify({
          value: {
            stalled_request_minutes: stalled,
            unclaimed_urgent_minutes: urgent,
          },
        }),
      });
      setConfigMsg(tOk("escalationSaved"));
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("saveEscalationDesc"));
    }
  };

  if (loading) return <LoadingState label="Loading admin review queue..." />;
  if (error) {
    return (
      <ErrorState
        title="Admin queue unavailable."
        description={error}
        onRetry={() => void loadData()}
      />
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3">
        <h2 className="font-display text-xl font-bold tracking-tight">
          Pending organization verifications
        </h2>
        {!queue || queue.organizations.length === 0 ? (
          <EmptyState
            title={tEmpty("adminQueueTitle")}
            description={tEmpty("adminQueueDesc")}
          />
        ) : (
          queue.organizations.map((org) => (
            <div
              key={org.id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
            >
              <div className="flex flex-col gap-1">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs uppercase text-fg-muted">
                    {org.type}
                  </span>
                  <StatusBadge variant="tight" label={org.verification_status} />
                </div>
                <p className="font-display text-lg font-bold">{org.display_name}</p>
                <p className="text-xs text-fg-muted">
                  {org.legal_name} · {org.city}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" onClick={() => void decideOrg(org.id, "approve")}>
                  Approve
                </Button>
                <Button
                  variant="danger"
                  size="sm"
                  onClick={() => void decideOrg(org.id, "reject")}
                >
                  Reject
                </Button>
              </div>
            </div>
          ))
        )}
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="font-display text-xl font-bold tracking-tight">
          Pending volunteer verifications
        </h2>
        {!queue || queue.volunteers.length === 0 ? (
          <EmptyState
            title="No volunteers waiting for review."
            description="New volunteer profiles awaiting approval will appear here."
          />
        ) : (
          queue.volunteers.map((vol) => (
            <div
              key={vol.user_id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
            >
              <div className="flex flex-col gap-1">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs uppercase text-fg-muted">
                    Volunteer
                  </span>
                  <StatusBadge variant="tight" label={vol.verification_status} />
                </div>
                <p className="font-mono text-sm font-semibold">{vol.user_id}</p>
                <p className="text-xs text-fg-muted">
                  Radius: {vol.service_radius_km} km · Vehicle:{" "}
                  {vol.has_vehicle ? "Yes" : "No"}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" onClick={() => void decideVolunteer(vol.user_id, "approve")}>
                  Approve
                </Button>
                <Button
                  variant="danger"
                  size="sm"
                  onClick={() => void decideVolunteer(vol.user_id, "reject")}
                >
                  Reject
                </Button>
              </div>
            </div>
          ))
        )}
      </section>

      <ImpactAnalyticsPanel />

      <section className="flex flex-col gap-3">
        <h2 className="font-display text-xl font-bold tracking-tight">
          Incidents &amp; anomaly review
        </h2>
        {incidents.length === 0 ? (
          <EmptyState
            title={tEmpty("adminIncidentsTitle")}
            description={tEmpty("adminIncidentsDesc")}
          />
        ) : (
          incidents.map((inc) => (
            <div
              key={inc.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4 text-sm"
            >
              <div>
                <span className="font-mono text-xs uppercase text-[var(--danger-text)]">{inc.category}</span>{" "}
                <StatusBadge
                  variant={inc.status === "open" ? "critical" : "confirmed"}
                  label={inc.status}
                />
                <p className="mt-1">{inc.description}</p>
              </div>
              {["open", "reviewing"].includes(inc.status) && (
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    onClick={() => void resolveIncident(inc.id, "resolved")}
                  >
                    Resolve
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => void resolveIncident(inc.id, "dismissed")}
                  >
                    Dismiss
                  </Button>
                </div>
              )}
            </div>
          ))
        )}
      </section>

      <section className="rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4">
        <h2 className="font-display text-lg font-bold tracking-tight">
          Escalation thresholds
        </h2>
        <form onSubmit={saveEscalationPolicy} className="mt-3 grid gap-3 md:grid-cols-3">
          <Input
            label="Stalled request (min)"
            type="number"
            min="1"
            max="1440"
            value={stalledReqMin}
            onChange={(e) => setStalledReqMin(e.target.value)}
          />
          <Input
            label="Urgent unclaimed window (min)"
            type="number"
            min="1"
            max="1440"
            value={urgentMin}
            onChange={(e) => setUrgentMin(e.target.value)}
          />
          <div className="flex items-end">
            <Button type="submit" variant="secondary">
              Save thresholds
            </Button>
          </div>
        </form>
        {configMsg && <p className="mt-2 font-mono text-xs">{configMsg}</p>}
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="font-display text-xl font-bold tracking-tight">
          Recent audit trail
        </h2>
        {audits.length === 0 ? (
          <EmptyState
            title="No audit events recorded yet."
            description="Verification approvals, rejections, and critical state changes appear here."
          />
        ) : (
          <div className="overflow-x-auto rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-bg-sunk uppercase tracking-wider text-fg-muted">
                  <th className="px-3 py-2">Entity</th>
                  <th className="px-3 py-2">Action</th>
                  <th className="px-3 py-2">Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {audits.map((entry) => (
                  <tr key={entry.id} className="border-b border-border last:border-b-0">
                    <td className="px-3 py-2 font-mono">{entry.entity_type}</td>
                    <td className="px-3 py-2 font-semibold">{entry.action}</td>
                    <td className="px-3 py-2 font-mono text-fg-muted">
                      {new Date(entry.created_at).toLocaleString("en-IN", {
                        timeZone: "Asia/Kolkata",
                      })}{" "}
                      IST
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
