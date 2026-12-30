"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Script from "next/script";
import { useTranslations } from "next-intl";
import { ErrorState } from "@/components/ui/state-notice";
import { apiFetch } from "@/lib/api-client";

export function GoogleSignInButton() {
  const tErr = useTranslations("states.error");
  const router = useRouter();
  const containerRef = useRef<HTMLDivElement>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const clientId = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID?.trim() ?? "";
  const isConfigured = Boolean(clientId && !clientId.startsWith("replace_me"));

  const handleCredential = useCallback(
    async (credential: string) => {
      setErrorMessage(null);
      setSubmitting(true);
      try {
        await apiFetch("/api/v1/auth/google", {
          method: "POST",
          body: JSON.stringify({ credential }),
        });
        router.push("/");
        router.refresh();
      } catch (err) {
        setErrorMessage(
          err instanceof Error ? err.message : tErr("googleFailedDesc")
        );
      } finally {
        setSubmitting(false);
      }
    },
    [router, tErr]
  );

  const initGoogle = useCallback(() => {
    if (!isConfigured || !clientId || !window.google || !containerRef.current) {
      return;
    }
    containerRef.current.innerHTML = "";
    window.google.accounts.id.initialize({
      client_id: clientId,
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
  }, [clientId, handleCredential, isConfigured, tErr]);

  useEffect(() => {
    initGoogle();
  }, [initGoogle]);

  if (!isConfigured) {
    return (
      <ErrorState
        title={tErr("googleConfigTitle")}
        description={tErr("googleConfigDesc")}
      />
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <Script
        src="https://accounts.google.com/gsi/client"
        strategy="afterInteractive"
        onLoad={initGoogle}
        onError={() =>
          setErrorMessage(
            "Couldn't load Google Sign-In script. Check your network connection or content blockers and retry."
          )
        }
      />
      <div
        ref={containerRef}
        aria-busy={submitting}
        className="min-h-11 flex items-center"
      />
      {submitting && (
        <p className="font-mono text-xs text-fg-muted">
          Verifying credential...
        </p>
      )}
      {errorMessage && (
        <ErrorState
          title={tErr("googleFailedTitle")}
          description={errorMessage}
          onRetry={() => setErrorMessage(null)}
        />
      )}
    </div>
  );
}
