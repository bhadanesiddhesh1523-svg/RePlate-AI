import Link from "next/link";
import { AppShell } from "@/components/shell/app-shell";
import type { ShellRole } from "@/components/shell/nav-config";
import { DemoWorkspace } from "@/features/demo/demo-workspace";

const VALID_ROLES = new Set<ShellRole>(["donor", "ngo", "volunteer", "admin"]);

export const metadata = {
  title: "Interactive DEMO — RescueBite AI",
  description: "Explore RescueBite AI workflows using clearly labelled synthetic DEMO records.",
};

export default async function DemoPage({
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
          href="/login"
          className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-border-strong bg-bg px-3 text-xs font-semibold text-fg hover:bg-bg-sunk"
        >
          Sign in
        </Link>
      }
    >
      <DemoWorkspace initialRole={role} />
    </AppShell>
  );
}
