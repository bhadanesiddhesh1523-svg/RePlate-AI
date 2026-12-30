"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { LoadingState } from "@/components/ui/state-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import type { ShellRole } from "@/components/shell/nav-config";
import { ApiError, apiFetch } from "@/lib/api-client";

interface MeMembership {
  organization_id: string;
  organization_type: string;
  verification_status: string;
  membership_role: string;
}

interface MePayload {
  id: string;
  email: string;
  display_name: string;
  is_platform_admin: boolean;
  memberships: MeMembership[];
  volunteer_status: string | null;
}

export function DashboardAuthGate({
  role,
  children,
}: {
  role: ShellRole;
  children: ReactNode;
}) {
  const [status, setStatus] = useState<"loading" | "authed" | "unauthed" | "offline">("loading");
  const [user, setUser] = useState<MePayload | null>(null);

  const checkSession = useCallback(async () => {
    setStatus("loading");
    try {
      const me = await apiFetch<MePayload>("/api/v1/me");
      setUser(me);
      setStatus("authed");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setUser(null);
        setStatus("unauthed");
      } else if (err instanceof ApiError && err.status === 403) {
        setUser(null);
        setStatus("unauthed");
      } else {
        setUser(null);
        setStatus("offline");
      }
    }
  }, []);

  useEffect(() => {
    void checkSession();
  }, [checkSession]);

  const handleLogout = async () => {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" });
    } catch {
      // Clear client state even if cookie was already expired
    } finally {
      setUser(null);
      setStatus("unauthed");
    }
  };

  if (status === "loading") {
    return <LoadingState label="Checking your session..." />;
  }

  if (status === "unauthed") {
    return (
      <section
        aria-label="Sign in required"
        className="mx-auto flex max-w-xl flex-col gap-4 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-6"
      >
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge variant="draft" label="Signed out" />
          <span className="font-mono text-xs uppercase text-fg-muted">
            {role} workspace
          </span>
        </div>

        <h1 className="font-display text-2xl font-bold tracking-tight text-fg">
          Sign in to open the {role} dashboard
        </h1>
        <p className="text-sm leading-relaxed text-fg-muted">
          Listings, notifications, analytics, and handover codes are protected by your
          verified account and organization membership.
        </p>

        <div className="flex flex-wrap items-center gap-3 pt-1">
          <Link
            href={`/demo?role=${role}`}
            className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-ink bg-turmeric px-5 py-2.5 text-sm font-semibold text-ink hover:bg-[#e3a314]"
          >
            Explore interactive DEMO
          </Link>
          <Link
            href="/login"
            className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-border-strong bg-bg px-4 py-2.5 text-sm font-semibold text-fg hover:bg-bg-sunk"
          >
            Sign in with Google
          </Link>
          <Link
            href="/"
            className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-border-strong bg-bg px-4 py-2.5 text-sm font-medium text-fg hover:bg-bg-sunk"
          >
            Back to overview
          </Link>
        </div>

        <p className="border-t border-border pt-3 text-xs text-fg-muted">
          Local setup note: Google Sign-In requires{" "}
          <code className="font-mono">GOOGLE_CLIENT_ID</code> in{" "}
          <code className="font-mono">backend/.env</code> and{" "}
          <code className="font-mono">NEXT_PUBLIC_GOOGLE_CLIENT_ID</code> in{" "}
          <code className="font-mono">frontend/.env</code>.
        </p>
      </section>
    );
  }

  if (status === "offline") {
    return (
      <section
        aria-label="Backend unreachable"
        className="mx-auto flex max-w-xl flex-col gap-4 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-6"
      >
        <StatusBadge variant="critical" label="API offline" />
        <h1 className="font-display text-2xl font-bold tracking-tight text-fg">
          Could not reach the RescueBite API
        </h1>
        <p className="text-sm leading-relaxed text-fg-muted">
          Make sure the FastAPI backend is running on port 8000 and connected to PostgreSQL.
        </p>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => void checkSession()}
            className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-ink bg-turmeric px-4 py-2 text-sm font-semibold text-ink hover:bg-[#e3a314]"
          >
            Try again
          </button>
          <Link
            href="/"
            className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-border-strong bg-bg px-4 py-2 text-sm font-medium text-fg hover:bg-bg-sunk"
          >
            Back to overview
          </Link>
        </div>
      </section>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      {user && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3 text-xs">
          <span className="font-mono text-fg-muted">
            Signed in as <strong className="text-fg">{user.display_name}</strong> ({user.email})
          </span>
          <button
            type="button"
            onClick={() => void handleLogout()}
            className="inline-flex min-h-9 items-center rounded-[6px] border border-border-strong bg-bg px-3 font-semibold text-fg hover:bg-bg-sunk"
          >
            Sign out
          </button>
        </div>
      )}
      {children}
    </div>
  );
}
