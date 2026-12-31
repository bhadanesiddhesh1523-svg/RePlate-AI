import Link from "next/link";
import { AppShell } from "@/components/shell/app-shell";
import type { ShellRole } from "@/components/shell/nav-config";
import { DashboardAuthGate } from "@/features/auth/dashboard-auth-gate";
import { RoleDashboardView } from "@/features/dashboards/role-dashboard-view";

const VALID_ROLES = new Set<ShellRole>(["donor", "ngo", "volunteer", "admin"]);

export default async function DashboardShellPage({
  searchParams,
}: {
  searchParams: Promise<{ role?: string; tab?: string }>;
}) {
  const params = await searchParams;
  const role: ShellRole =
    params.role && VALID_ROLES.has(params.role as ShellRole)
      ? (params.role as ShellRole)
      : "donor";

  return (
    <AppShell
      role={role}
      activeNavId={params.tab}
      headerAction={
        <Link
          href={`/demo?role=${role}`}
          className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-border-strong bg-bg px-3 text-xs font-semibold text-fg hover:bg-bg-sunk"
        >
          DEMO
        </Link>
      }
    >
      <DashboardAuthGate role={role} tab={params.tab}>
        <RoleDashboardView role={role} tab={params.tab} />
      </DashboardAuthGate>
    </AppShell>
  );
}
