import { getTranslations } from "next-intl/server";
import type { ShellRole } from "@/components/shell/nav-config";
import { StatusBadge } from "@/components/ui/status-badge";
import { AdminReviewPanel } from "@/features/admin/admin-review-panel";
import { HelpAssistantPanel } from "@/features/ai/help-assistant-panel";
import { ImpactAnalyticsPanel } from "@/features/analytics/impact-analytics-panel";
import { BrowseDonationsPanel } from "@/features/donations/browse-donations-panel";
import { DonorListingsPanel } from "@/features/donations/donor-listings-panel";
import { NotificationsPanel } from "@/features/notifications/notifications-panel";
import { OrgOnboardingPanel } from "@/features/onboarding/org-onboarding-panel";
import { VolunteerWorkspacePanel } from "@/features/volunteers/volunteer-workspace-panel";

export async function RoleDashboardView({
  role,
  tab,
}: {
  role: ShellRole;
  tab?: string;
}) {
  const tEmpty = await getTranslations("states.empty");

  if (tab === "org" || (tab === "profile" && role !== "volunteer")) {
    return <OrgOnboardingPanel />;
  }

  if (role === "donor") {
    return (
      <div className="flex flex-col gap-6">
        {tab === "requests" && (
          <p className="rounded-[2px] border border-border bg-bg-sunk px-3 py-2 font-mono text-xs text-fg-muted">
            Incoming NGO requests are shown inline under each published listing below.
          </p>
        )}
        <DonorListingsPanel />
        {tab !== "listings" && tab !== "requests" && (
          <>
            <NotificationsPanel />
            <ImpactAnalyticsPanel />
            <HelpAssistantPanel />
          </>
        )}
      </div>
    );
  }

  if (role === "ngo") {
    return (
      <div className="flex flex-col gap-6">
        {(tab === "requests" || tab === "deliveries") && (
          <p className="rounded-[2px] border border-border bg-bg-sunk px-3 py-2 font-mono text-xs text-fg-muted">
            {tab === "requests"
              ? "Active requests and reservations appear below the browse grid."
              : "Active deliveries and handover stubs appear below your confirmed allocations."}
          </p>
        )}
        <BrowseDonationsPanel />
        {tab !== "requests" && tab !== "deliveries" && (
          <>
            <NotificationsPanel />
            <ImpactAnalyticsPanel />
            <HelpAssistantPanel />
          </>
        )}
      </div>
    );
  }

  if (role === "volunteer") {
    return (
      <div className="flex flex-col gap-6">
        {(tab === "active" || tab === "schedule" || tab === "profile") && (
          <p className="rounded-[2px] border border-border bg-bg-sunk px-3 py-2 font-mono text-xs text-fg-muted">
            {tab === "active"
              ? "Manage your assigned pickups and OTP/QR handovers under Assigned tasks."
              : "Update your service radius, vehicle availability, and operating window below."}
          </p>
        )}
        <VolunteerWorkspacePanel />
        {tab !== "active" && tab !== "schedule" && tab !== "profile" && (
          <>
            <NotificationsPanel />
            <HelpAssistantPanel />
          </>
        )}
      </div>
    );
  }

  if (tab === "review" || tab === "audit" || tab === "incidents") {
    return <AdminReviewPanel />;
  }

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-2">
            <StatusBadge variant="open" label="ADMIN" />
          </div>
          <h1 className="font-display text-2xl font-bold tracking-tight">
            Admin Operations Board
          </h1>
          <p className="text-sm text-fg-muted">{tEmpty("adminNeedsActionDesc")}</p>
        </div>
      </section>

      <AdminReviewPanel />
      <NotificationsPanel />
      <HelpAssistantPanel />
    </div>
  );
}
