import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { QuantityLedger } from "@/components/rescue/quantity-ledger";
import type { ShellRole } from "@/components/shell/nav-config";
import { EmptyState } from "@/components/ui/state-notice";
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

  const roleEmptyCopy: Record<ShellRole, { title: string; description: string }> = {
    donor: {
      title: tEmpty("donorNeedsActionTitle"),
      description: tEmpty("donorNeedsActionDesc"),
    },
    ngo: {
      title: tEmpty("ngoNeedsActionTitle"),
      description: tEmpty("ngoNeedsActionDesc"),
    },
    volunteer: {
      title: tEmpty("volunteerNeedsActionTitle"),
      description: tEmpty("volunteerNeedsActionDesc"),
    },
    admin: {
      title: tEmpty("adminNeedsActionTitle"),
      description: tEmpty("adminNeedsActionDesc"),
    },
  };
  if (tab === "org" || tab === "profile") {
    return <OrgOnboardingPanel />;
  }
  if (role === "donor") {
    return (
      <div className="flex flex-col gap-6">
        <DonorListingsPanel />
        <NotificationsPanel />
        <ImpactAnalyticsPanel />
        <HelpAssistantPanel />
      </div>
    );
  }
  if (role === "ngo") {
    return (
      <div className="flex flex-col gap-6">
        <BrowseDonationsPanel />
        <NotificationsPanel />
        <ImpactAnalyticsPanel />
        <HelpAssistantPanel />
      </div>
    );
  }
  if (role === "volunteer") {
    return (
      <div className="flex flex-col gap-6">
        <VolunteerWorkspacePanel />
        <NotificationsPanel />
        <HelpAssistantPanel />
      </div>
    );
  }
  if (role === "admin" && (tab === "review" || tab === "audit" || tab === "incidents")) {
    return <AdminReviewPanel />;
  }

  const copy = roleEmptyCopy[role];

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-2">
            <StatusBadge variant="open" label={role.toUpperCase()} />
            <span className="font-mono text-xs text-fg-muted">
              surface={role === "admin" ? "night" : "paper"}
            </span>
          </div>
          <h1 className="font-display text-2xl font-bold tracking-tight">
            Needs action now
          </h1>
        </div>

        <div className="flex flex-wrap gap-2" role="group" aria-label="Role view">
          {(["donor", "ngo", "volunteer", "admin"] as const).map((r) => (
            <Link
              key={r}
              href={`/dashboard?role=${r}`}
              className={`inline-flex min-h-11 items-center rounded-[6px] border px-3 text-xs font-semibold capitalize ${
                r === role
                  ? "border-ink bg-turmeric text-ink"
                  : "border-border-strong bg-bg-raised text-fg hover:bg-bg-sunk"
              }`}
            >
              {r}
            </Link>
          ))}
        </div>
      </section>

      <EmptyState title={copy.title} description={copy.description} />

      <section aria-label="Quantity summary" className="flex flex-col gap-2">
        <h2 className="font-mono text-xs uppercase tracking-wider text-fg-muted">
          Quantity ledger
        </h2>
        <QuantityLedger posted={0} requested={0} allocated={0} collected={0} unit="kg" />
      </section>

      <AdminReviewPanel />
      <NotificationsPanel />
      <HelpAssistantPanel />
    </div>
  );
}
