"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ErrorState, LoadingState } from "@/components/ui/state-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiFetch } from "@/lib/api-client";

interface NotificationItem {
  id: string;
  type: string;
  payload: Record<string, unknown>;
  read_at: string | null;
  delivery_state: string;
  created_at: string;
}

interface InboxResponse {
  email_configured: boolean;
  items: NotificationItem[];
}

export function NotificationsPanel() {
  const tEmpty = useTranslations("states.empty");
  const tErr = useTranslations("states.error");
  const [inbox, setInbox] = useState<InboxResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<InboxResponse>("/api/v1/notifications");
      setInbox(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("loadNotificationsDesc"));
    } finally {
      setLoading(false);
    }
  }, [tErr]);

  useEffect(() => {
    void load();
  }, [load]);

  const markRead = async (id: string) => {
    try {
      const updated = await apiFetch<NotificationItem>(`/api/v1/notifications/${id}/read`, {
        method: "POST",
      });
      setInbox((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items.map((item) =>
                item.id === id ? { ...item, read_at: updated.read_at ?? new Date().toISOString() } : item
              ),
            }
          : prev
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("markNotificationReadDesc"));
    }
  };

  if (loading) return <LoadingState label="Loading notifications..." />;
  if (error) {
    return (
      <ErrorState
        title="Notifications unavailable."
        description={error}
        onRetry={() => void load()}
      />
    );
  }

  return (
    <section
      aria-label="Notifications inbox"
      className="rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2">
        <h2 className="font-display text-lg font-bold tracking-tight">Notifications</h2>
        <StatusBadge
          variant={inbox?.email_configured ? "confirmed" : "draft"}
          label={
            inbox?.email_configured
              ? "Email + in-app active"
              : "In-app only (email unconfigured)"
          }
        />
      </div>

      {!inbox || inbox.items.length === 0 ? (
        <p className="mt-3 text-sm text-fg-muted">{tEmpty("notificationsDesc")}</p>
      ) : (
        <ul className="mt-3 flex flex-col gap-2">
          {inbox.items.map((item) => {
            const msg =
              typeof item.payload?.message === "string"
                ? item.payload.message
                : item.type.replaceAll("_", " ");
            return (
              <li
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-border bg-bg p-3 text-sm"
              >
                <div>
                  <span className="font-mono text-xs uppercase text-fg-muted">
                    {item.type}
                  </span>
                  <p className={item.read_at ? "text-fg-muted" : "font-medium text-fg"}>
                    {msg}
                  </p>
                  <p className="font-mono text-xs text-fg-muted">
                    {new Date(item.created_at).toLocaleString("en-IN", {
                      timeZone: "Asia/Kolkata",
                    })}{" "}
                    IST
                  </p>
                </div>
                {!item.read_at && (
                  <Button size="sm" variant="secondary" onClick={() => void markRead(item.id)}>
                    Mark read
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
