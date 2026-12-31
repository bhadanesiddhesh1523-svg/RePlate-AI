"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import Script from "next/script";
import { useTranslations } from "next-intl";
import { ErrorState, LoadingState } from "@/components/ui/state-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiFetch, hasCsrfSessionHint } from "@/lib/api-client";
import {
  resolveDefaultDashboardPath,
  sanitizeNextPath,
  type MePayload,
} from "@/lib/auth-routing";

interface AuthConfigPayload {
  google_enabled: boolean;
  google_client_id: string | null;
}

interface AuthSessionPayload {
  user: MePayload;
  csrf_token: string;
}

function isRealClientId(value: string | null | undefined): value is string {
  if (!value) return false;
  const trimmed = value.trim();
  return Boolean(
    trimmed && !trimmed.startsWith("replace_me") && !trimmed.startsWith("your_")
  );
}

export function GoogleSignInButton({ nextPath }: { nextPath?: string }) {
  const tErr = useTranslations("states.error");
  const router = useRouter();
  const containerRef = useRef<HTMLDivElement>(null);
  const [configLoading, setConfigLoading] = useState(true);
  const [backendConfig, setBackendConfig] = useState<AuthConfigPayload | null>(null);
  const [configError, setConfigError] = useState<string | null>(null);
  const [existingUser, setExistingUser] = useState<MePayload | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [scriptLoaded, setScriptLoaded] = useState(false);
  const [retryNonce, setRetryNonce] = useState(0);

  const envClientIdRaw = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID?.trim() ?? "";
  const envClientId = isRealClientId(envClientIdRaw) ? envClientIdRaw : null;
  const backendClientId = isRealClientId(backendConfig?.google_client_id)
    ? backendConfig.google_client_id
    : null;
  const hasMismatch = Boolean(envClientId && backendClientId && envClientId !== backendClientId);
  const effectiveClientId = hasMismatch ? null : envClientId ?? backendClientId;
  const isConfigured = Boolean(
    effectiveClientId && (!backendConfig || backendConfig.google_enabled)
  );

  const safeNext = sanitizeNextPath(nextPath);

  useEffect(() => {
    let active = true;
    async function loadState() {
      setConfigLoading(true);
      setConfigError(null);
      try {
        const cfg = await apiFetch<AuthConfigPayload>("/api/v1/auth/config");
        if (!active) return;
        setBackendConfig(cfg);
      } catch (err) {
        if (!active) return;
        setBackendConfig(null);
        setConfigError(
          err instanceof Error
            ? err.message
            : "Could not verify backend OAuth configuration."
        );
      }

      if (hasCsrfSessionHint()) {
        try {
          const me = await apiFetch<MePayload>("/api/v1/me");
          if (active) setExistingUser(me);
        } catch {
          if (active) setExistingUser(null);
        }
      } else if (active) {
        setExistingUser(null);
      }

      if (active) setConfigLoading(false);
    }
    void loadState();
    return () => {
      active = false;
    };
  }, [retryNonce]);

  const handleCredential = useCallback(
    async (credential: string) => {
      setErrorMessage(null);
      setSubmitting(true);
      try {
        const session = await apiFetch<AuthSessionPayload>("/api/v1/auth/google", {
          method: "POST",
          body: JSON.stringify({ credential }),
        });
        const target = safeNext ?? resolveDefaultDashboardPath(session.user);
        router.push(target);
        router.refresh();
      } catch (err) {
        setErrorMessage(
          err instanceof Error ? err.message : tErr("googleFailedDesc")
        );
      } finally {
        setSubmitting(false);
      }
    },
    [router, safeNext, tErr]
  );

  const initGoogle = useCallback(() => {
    if (
      !isConfigured ||
      !effectiveClientId ||
      !window.google ||
      !containerRef.current
    ) {
      return;
    }
    containerRef.current.innerHTML = "";
    window.google.accounts.id.initialize({
      client_id: effectiveClientId,
      auto_select: false,
      cancel_on_tap_outside: true,
      callback: (res) => {
        if (res.credential) {
          void handleCredential(res.credential);
        } else {
          setErrorMessage(tErr("googleNoCredential"));
        }
      },
    });
    window.google.accounts.id.renderButton(containerRef.current, {
      theme: "outline",
      size: "large",
      type: "standard",
      shape: "rectangular",
      text: "signin_with",
    });
  }, [effectiveClientId, handleCredential, isConfigured, tErr]);

  useEffect(() => {
    if (scriptLoaded || window.google) {
      initGoogle();
    }
  }, [initGoogle, scriptLoaded, retryNonce]);

  const handleLogout = async () => {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" });
    } catch {
      // Clear local state even if backend session already expired
    } finally {
      setExistingUser(null);
      router.refresh();
    }
  };

  if (configLoading) {
    return <LoadingState label="Checking Google sign-in configuration..." />;
  }

  if (existingUser) {
    const dashboardHref = safeNext ?? resolveDefaultDashboardPath(existingUser);
    return (
      <div className="flex flex-col gap-3 rounded-[2px] border border-border-strong bg-bg-sunk p-4">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge variant="confirmed" label="Signed in" />
          <span className="font-mono text-xs text-fg-muted">{existingUser.email}</span>
        </div>
        <p className="text-sm text-fg">
          Signed in as <strong>{existingUser.display_name}</strong>.
        </p>
        <div className="flex flex-wrap gap-2">
          <Link
            href={dashboardHref}
            className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-ink bg-turmeric px-4 text-sm font-semibold text-ink hover:bg-[#e3a314]"
          >
            Open dashboard
          </Link>
          <button
            type="button"
            onClick={() => void handleLogout()}
            className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-border-strong bg-bg px-4 text-sm font-semibold text-fg hover:bg-bg-raised"
          >
            Sign out
          </button>
        </div>
      </div>
    );
  }

  if (hasMismatch) {
    return (
      <ErrorState
        title="Google OAuth Client ID mismatch."
        description="NEXT_PUBLIC_GOOGLE_CLIENT_ID in frontend/.env.local (or frontend/.env) does not match GOOGLE_CLIENT_ID in backend/.env. Update both to use the same Web application OAuth 2.0 Client ID."
        onRetry={() => setRetryNonce((n) => n + 1)}
      />
    );
  }

  if (!isConfigured) {
    const desc = configError
      ? `${tErr("googleConfigDesc")} (Backend check failed: ${configError})`
      : tErr("googleConfigDesc");
    return (
      <div className="flex flex-col gap-3">
        <ErrorState
          title={tErr("googleConfigTitle")}
          description={desc}
          onRetry={() => setRetryNonce((n) => n + 1)}
        />
        <p className="text-xs text-fg-muted">
          Authorized JavaScript origin for local dev:{" "}
          <code className="font-mono">http://localhost:3000</code>.
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <Script
        src="https://accounts.google.com/gsi/client"
        strategy="afterInteractive"
        onLoad={() => {
          setScriptLoaded(true);
          initGoogle();
        }}
        onError={() =>
          setErrorMessage(
            "Couldn't load Google Sign-In script. Check your network connection or content blockers and retry."
          )
        }
      />
      {!envClientId && backendClientId && (
        <p className="rounded-[2px] border border-border bg-bg-sunk px-3 py-2 text-xs text-fg-muted">
          Using backend Google OAuth Client ID fallback. Set{" "}
          <code className="font-mono">NEXT_PUBLIC_GOOGLE_CLIENT_ID</code> in{" "}
          <code className="font-mono">frontend/.env.local</code> for explicit configuration.
        </p>
      )}
      <div
        ref={containerRef}
        aria-busy={submitting}
        className={`min-h-11 flex items-center ${submitting ? "pointer-events-none opacity-60" : ""}`}
      />
      {submitting && (
        <p role="status" className="font-mono text-xs text-fg-muted">
          Verifying Google credential with RePlate AI server...
        </p>
      )}
      {errorMessage && (
        <ErrorState
          title={tErr("googleFailedTitle")}
          description={errorMessage}
          onRetry={() => {
            setErrorMessage(null);
            setRetryNonce((n) => n + 1);
            initGoogle();
          }}
        />
      )}
    </div>
  );
}
