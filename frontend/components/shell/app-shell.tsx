"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import { Menu, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { StatusBadge } from "@/components/ui/status-badge";
import { LanguageSwitch } from "./language-switch";
import {
  getSurfaceForRole,
  ROLE_NAV_ITEMS,
  type ShellRole,
} from "./nav-config";

export interface AppShellProps {
  role: ShellRole;
  activeNavId?: string;
  headerAction?: ReactNode;
  children: ReactNode;
}

function RescueBiteMark() {
  return (
    <svg
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <path
        d="M3 5a1 1 0 0 1 1-1h13.5a3.5 3.5 0 0 0 3.5 3.5V19a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V5Z"
        fill="var(--turmeric)"
        stroke="currentColor"
        strokeWidth="1.75"
      />
      <line
        x1="7"
        y1="10"
        x2="15"
        y2="10"
        stroke="#17140F"
        strokeWidth="1.75"
      />
      <line
        x1="7"
        y1="14"
        x2="12"
        y2="14"
        stroke="#17140F"
        strokeWidth="1.75"
      />
    </svg>
  );
}

export function AppShell({
  role,
  activeNavId,
  headerAction,
  children,
}: AppShellProps) {
  const tCommon = useTranslations("common");
  const tNav = useTranslations("nav");
  const [tabletMenuOpen, setTabletMenuOpen] = useState(false);
  const menuButtonRef = useRef<HTMLButtonElement | null>(null);

  const surface = getSurfaceForRole(role);
  const items = ROLE_NAV_ITEMS[role];
  const currentId = activeNavId ?? items[0]?.id;

  const closeTabletMenu = () => {
    setTabletMenuOpen(false);
    menuButtonRef.current?.focus();
  };

  useEffect(() => {
    if (!tabletMenuOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setTabletMenuOpen(false);
        menuButtonRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [tabletMenuOpen]);

  return (
    <div
      data-surface={surface}
      className="min-h-screen bg-bg text-fg flex flex-col lg:flex-row"
    >
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-[6px] focus:bg-turmeric focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-ink"
      >
        {tCommon("skipToContent")}
      </a>

      {/* Desktop persistent sidebar (lg+) */}
      <aside
        aria-label="Primary sidebar"
        className="hidden lg:flex lg:w-60 lg:shrink-0 lg:flex-col lg:border-r-[1.5px] lg:border-border-strong lg:bg-bg-raised"
      >
        <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-4">
          <Link href="/" className="flex items-center gap-2 font-display text-lg font-extrabold tracking-tight">
            <RescueBiteMark />
            <span>
              RescueBite <span className="font-mono text-xs font-semibold">AI</span>
            </span>
          </Link>
        </div>

        <div className="px-4 pt-4 pb-2">
          <StatusBadge variant="draft" label={role.toUpperCase()} />
        </div>

        <nav aria-label="Role navigation" className="flex flex-1 flex-col gap-1 px-3 py-2">
          {items.map((item) => {
            const active = item.id === currentId;
            const Icon = item.Icon;
            return (
              <Link
                key={item.id}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`flex min-h-11 items-center gap-3 rounded-[6px] px-3 py-2 text-sm font-medium transition-colors duration-150 ${
                  active
                    ? "border-[1.5px] border-ink bg-turmeric font-semibold text-ink"
                    : "text-fg hover:bg-bg-sunk"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                <span>{tNav(item.labelKey)}</span>
              </Link>
            );
          })}
        </nav>
      </aside>

      {/* Tablet collapsible drawer (md only) */}
      {tabletMenuOpen && (
        <div className="fixed inset-0 z-40 hidden md:flex lg:hidden">
          <div
            aria-hidden="true"
            onClick={closeTabletMenu}
            className="fixed inset-0 bg-ink/50"
          />
          <aside
            id="tablet-sidebar"
            aria-label="Collapsible tablet navigation"
            className="relative z-50 flex w-64 flex-col border-r-[1.5px] border-border-strong bg-bg-raised p-4"
          >
            <div className="flex items-center justify-between pb-4 border-b border-border">
              <span className="font-display text-lg font-extrabold tracking-tight">
                RescueBite <span className="font-mono text-xs font-semibold">AI</span>
              </span>
              <button
                type="button"
                aria-label={tCommon("closeMenu")}
                onClick={closeTabletMenu}
                className="flex min-h-11 min-w-11 items-center justify-center rounded-[6px] border border-border-strong bg-bg text-fg"
              >
                <X className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
              </button>
            </div>
            <nav aria-label="Tablet role navigation" className="mt-4 flex flex-col gap-1">
              {items.map((item) => {
                const active = item.id === currentId;
                const Icon = item.Icon;
                return (
                  <Link
                    key={item.id}
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    onClick={() => setTabletMenuOpen(false)}
                    className={`flex min-h-11 items-center gap-3 rounded-[6px] px-3 py-2 text-sm font-medium ${
                      active
                        ? "border-[1.5px] border-ink bg-turmeric font-semibold text-ink"
                        : "text-fg hover:bg-bg-sunk"
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                    <span>{tNav(item.labelKey)}</span>
                  </Link>
                );
              })}
            </nav>
          </aside>
        </div>
      )}

      {/* Main column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex min-h-16 items-center justify-between gap-3 border-b-[1.5px] border-border-strong bg-bg-raised px-4 sm:px-6">
          <div className="flex items-center gap-2 min-w-0">
            <button
              ref={menuButtonRef}
              type="button"
              aria-label={tCommon("openMenu")}
              aria-expanded={tabletMenuOpen}
              aria-controls="tablet-sidebar"
              onClick={() => setTabletMenuOpen(true)}
              className="hidden md:inline-flex lg:hidden min-h-11 min-w-11 items-center justify-center rounded-[6px] border border-border-strong bg-bg text-fg"
            >
              <Menu className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
            </button>
            <Link
              href="/"
              className="flex items-center gap-2 font-display text-base font-extrabold tracking-tight lg:hidden"
            >
              <RescueBiteMark />
              <span className="truncate">
                RescueBite <span className="font-mono text-xs font-semibold">AI</span>
              </span>
            </Link>
            <span className="hidden lg:inline-block font-mono text-xs uppercase tracking-wider text-fg-muted">
              Dispatch Desk · {role}
            </span>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {headerAction}
            <LanguageSwitch />
          </div>
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full max-w-[1200px] flex-1 px-4 py-6 pb-24 md:pb-8 sm:px-6"
        >
          {children}
        </main>
      </div>

      {/* Mobile 4-item bottom nav (< md) */}
      <nav
        aria-label="Mobile bottom navigation"
        className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-4 border-t-[1.5px] border-border-strong bg-bg-raised md:hidden"
      >
        {items.slice(0, 4).map((item) => {
          const active = item.id === currentId;
          const Icon = item.Icon;
          return (
            <Link
              key={item.id}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={`flex min-h-14 flex-col items-center justify-center gap-0.5 px-1 py-1.5 text-[11px] font-medium ${
                active
                  ? "border-t-2 border-ink bg-turmeric font-semibold text-ink"
                  : "text-fg-muted hover:text-fg"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
              <span className="truncate max-w-full">{tNav(item.labelKey)}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
