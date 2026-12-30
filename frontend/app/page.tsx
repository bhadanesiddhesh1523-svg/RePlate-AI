import Link from "next/link";
import { getLocale, getTranslations } from "next-intl/server";
import { HandoverStub } from "@/components/rescue/handover-stub";
import { QuantityLedger } from "@/components/rescue/quantity-ledger";
import { RescueTicket } from "@/components/rescue/rescue-ticket";
import { LanguageSwitch } from "@/components/shell/language-switch";
import { StatusBadge } from "@/components/ui/status-badge";

function RescueBiteMark() {
  return (
    <svg
      width="28"
      height="28"
      viewBox="0 0 28 28"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <path
        d="M3 5C3 3.895 3.895 3 5 3H19.2C19.07 3.47 19 3.97 19 4.5C19 7.538 21.462 10 24.5 10C24.67 10 24.836 9.992 25 9.977V23C25 24.105 24.105 25 23 25H5C3.895 25 3 24.105 3 23V5Z"
        fill="#F2B01E"
        stroke="#17140F"
        strokeWidth="1.75"
      />
      <path
        d="M7 11H16M7 16H20M7 20H14"
        stroke="#17140F"
        strokeWidth="1.75"
        strokeLinecap="square"
      />
    </svg>
  );
}

export default async function HomePage() {
  const [locale, t, tCommon, tApp] = await Promise.all([
    getLocale(),
    getTranslations("landing"),
    getTranslations("common"),
    getTranslations("app"),
  ]);

  const nowMs = Date.now();
  const serverTime = new Date(nowMs).toISOString();
  const isoOffset = (minutes: number) => new Date(nowMs + minutes * 60_000).toISOString();

  const timelineStops = [
    { label: t("timeline.step1Label"), body: t("timeline.step1Body") },
    { label: t("timeline.step2Label"), body: t("timeline.step2Body") },
    { label: t("timeline.step3Label"), body: t("timeline.step3Body") },
    { label: t("timeline.step4Label"), body: t("timeline.step4Body") },
    { label: t("timeline.step5Label"), body: t("timeline.step5Body") },
  ];

  const refuseItems = [
    { code: "01", title: t("refuse.item1Title"), body: t("refuse.item1Body") },
    { code: "02", title: t("refuse.item2Title"), body: t("refuse.item2Body") },
    { code: "03", title: t("refuse.item3Title"), body: t("refuse.item3Body") },
    { code: "04", title: t("refuse.item4Title"), body: t("refuse.item4Body") },
  ];

  const matchWeights = [
    { label: "Urgency", pct: 30 },
    { label: "Distance", pct: 25 },
    { label: "Quantity fit", pct: 20 },
    { label: "Compatibility", pct: 15 },
    { label: "Capacity", pct: 10 },
  ];

  return (
    <div lang={locale} className="min-h-screen bg-bg text-fg">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-[6px] focus:border-2 focus:border-ink focus:bg-turmeric focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-ink"
      >
        {tCommon("skipToContent")}
      </a>

      <header className="border-b-[1.5px] border-border-strong bg-bg-raised">
        <div className="mx-auto flex max-w-[1200px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Link href="/" className="inline-flex min-h-11 items-center gap-2.5">
            <RescueBiteMark />
            <span className="inline-flex items-baseline gap-1.5">
              <span className="font-display text-xl font-extrabold tracking-tight text-fg">
                {tApp("name")}
              </span>
              <span className="rounded-[2px] border border-border-strong bg-bg-sunk px-1.5 py-0.5 font-mono text-[11px] font-semibold uppercase tracking-wider text-fg">
                {tApp("aiTag")}
              </span>
            </span>
          </Link>

          <div className="flex flex-wrap items-center gap-2 sm:gap-3">
            <Link
              href="/demo"
              className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-ink bg-turmeric px-3.5 text-sm font-semibold text-ink hover:bg-[#e3a314]"
            >
              Try demo
            </Link>
            <LanguageSwitch />
            <Link
              href="/login"
              className="inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-border-strong bg-bg px-3.5 text-sm font-semibold text-fg hover:bg-bg-sunk"
            >
              {tCommon("signIn")}
            </Link>
          </div>
        </div>
      </header>

      <main id="main-content" className="mx-auto flex max-w-[1200px] flex-col gap-16 px-4 py-10 sm:px-6 sm:py-14">
        {/* 1. Asymmetric Hero + Cropped Stack of 3 DEMO RescueTickets */}
        <section
          aria-labelledby="hero-heading"
          className="grid items-start gap-10 lg:grid-cols-12"
        >
          <div className="flex min-w-0 flex-col items-start gap-6 lg:col-span-7 lg:pt-4">
            <p className="font-mono text-xs uppercase tracking-wider text-fg-muted">
              {t("eyebrow")}
            </p>
            <h1
              id="hero-heading"
              className="font-display text-4xl font-extrabold leading-[1.06] tracking-tight text-fg sm:text-5xl lg:text-6xl"
            >
              {t("h1")}
            </h1>
            <p className="max-w-xl text-base leading-relaxed text-fg-muted sm:text-lg">
              {t("sub")}
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                href="/dashboard?role=donor"
                className="inline-flex min-h-11 items-center justify-center rounded-[6px] border-[1.5px] border-ink bg-turmeric px-5 py-2.5 text-sm font-semibold text-ink hover:bg-[#e3a314]"
              >
                {t("ctaDonor")}
              </Link>
              <Link
                href="/dashboard?role=ngo"
                className="inline-flex min-h-11 items-center justify-center rounded-[6px] border-[1.5px] border-border-strong bg-bg-raised px-5 py-2.5 text-sm font-medium text-fg hover:bg-bg-sunk"
              >
                {t("ctaNgo")}
              </Link>
              <Link
                href="/dashboard?role=volunteer"
                className="inline-flex min-h-11 items-center justify-center rounded-[6px] border-[1.5px] border-border-strong bg-bg-raised px-5 py-2.5 text-sm font-medium text-fg hover:bg-bg-sunk"
              >
                {t("ctaVolunteer")}
              </Link>
            </div>
          </div>

          <div className="flex min-w-0 flex-col gap-3 lg:col-span-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-mono text-xs font-semibold uppercase tracking-wider text-fg-muted">
                {t("demoStackLabel")}
              </h2>
              <StatusBadge variant="demo" label={tCommon("demoBadge")} />
            </div>

            <div
              aria-label={t("demoStackLabel")}
              className="relative overflow-hidden rounded-[2px] border-[1.5px] border-border-strong bg-bg-sunk p-3 pb-0"
            >
              <div className="flex flex-col">
                <div className="relative z-30">
                  <RescueTicket
                    ticketCode="RB-DEMO-104"
                    donorName="DEMO Kitchen Nashik"
                    title="Steamed rice & dal tadka"
                    quantity={{ value: 18, unit: "kg" }}
                    diet="Veg"
                    urgencyLevel="open"
                    windowStartsAt={isoOffset(-60)}
                    windowEndsAt={isoOffset(160)}
                    serverTime={serverTime}
                    areaLabel="College Road (~1 km)"
                    status={{ variant: "open", label: "Open" }}
                    isDemo
                  />
                </div>
                <div className="relative z-20 -mt-3 sm:ml-3">
                  <RescueTicket
                    ticketCode="RB-DEMO-107"
                    donorName="DEMO Canteen Gangapur"
                    title="Chapati & mixed veg curry"
                    quantity={{ value: 12, unit: "kg" }}
                    diet="Veg"
                    urgencyLevel="tight"
                    windowStartsAt={isoOffset(-110)}
                    windowEndsAt={isoOffset(58)}
                    serverTime={serverTime}
                    areaLabel="Gangapur Road (~1 km)"
                    status={{ variant: "tight", label: "Tight" }}
                    isDemo
                  />
                </div>
                <div className="relative z-10 -mt-3 -mb-5 sm:ml-6">
                  <RescueTicket
                    ticketCode="RB-DEMO-109"
                    donorName="DEMO Hotel Panchavati"
                    title="Packed dinner boxes"
                    quantity={{ value: 24, unit: "boxes" }}
                    diet="Mixed"
                    urgencyLevel="critical"
                    windowStartsAt={isoOffset(-140)}
                    windowEndsAt={isoOffset(22)}
                    serverTime={serverTime}
                    areaLabel="Panchavati (~1 km)"
                    status={{ variant: "critical", label: "Critical" }}
                    isDemo
                  />
                </div>
              </div>
            </div>
            <p className="text-xs text-fg-muted">{t("demoStackNote")}</p>
          </div>
        </section>

        {/* 2. How a rescue runs — Horizontal 5-stop timeline */}
        <section
          aria-labelledby="timeline-heading"
          className="flex flex-col gap-6 border-t-[1.5px] border-border-strong pt-10"
        >
          <div className="flex flex-col gap-1.5">
            <h2
              id="timeline-heading"
              className="font-display text-2xl font-bold tracking-tight text-fg sm:text-3xl"
            >
              {t("timelineTitle")}
            </h2>
            <p className="text-sm text-fg-muted">{t("timelineSubtitle")}</p>
          </div>

          <div className="relative">
            <div
              aria-hidden="true"
              className="absolute left-0 right-0 top-5 hidden h-[1.5px] bg-border-strong md:block"
            />
            <ol className="grid grid-cols-1 gap-4 md:grid-cols-5">
              {timelineStops.map((stop, idx) => (
                <li
                  key={stop.label}
                  className="relative flex flex-col gap-2 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex h-6 items-center rounded-[2px] border border-ink bg-bg-sunk px-2 font-mono text-xs font-semibold text-fg">
                      {stop.label}
                    </span>
                    <span className="font-mono text-xs text-fg-muted">
                      {String(idx + 1)}/5
                    </span>
                  </div>
                  <p className="text-sm leading-relaxed text-fg-muted">{stop.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* 3. What we refuse to do — Trust section (4 plain statements) */}
        <section
          aria-labelledby="refuse-heading"
          className="flex flex-col gap-6 border-t-[1.5px] border-border-strong pt-10"
        >
          <div className="flex flex-col gap-1.5">
            <h2
              id="refuse-heading"
              className="font-display text-2xl font-bold tracking-tight text-fg sm:text-3xl"
            >
              {t("refuseTitle")}
            </h2>
            <p className="text-sm text-fg-muted">{t("refuseSubtitle")}</p>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {refuseItems.map((item) => (
              <div
                key={item.code}
                className="flex flex-col gap-2 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-5"
              >
                <div className="flex items-baseline gap-2.5">
                  <span className="font-mono text-xs font-semibold text-chili">
                    {item.code}
                  </span>
                  <h3 className="font-display text-lg font-bold tracking-tight text-fg">
                    {item.title}
                  </h3>
                </div>
                <p className="text-sm leading-relaxed text-fg-muted">{item.body}</p>
              </div>
            ))}
          </div>
        </section>

        {/* 4. Donor / NGO / Volunteer blocks — Three distinct layouts */}
        <section
          aria-labelledby="roles-heading"
          className="flex flex-col gap-8 border-t-[1.5px] border-border-strong pt-10"
        >
          <h2
            id="roles-heading"
            className="font-display text-2xl font-bold tracking-tight text-fg sm:text-3xl"
          >
            {t("rolesTitle")}
          </h2>

          {/* Layout A: Donor wide split ledger band */}
          <div className="grid gap-6 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-6 lg:grid-cols-12 lg:items-center">
            <div className="flex min-w-0 flex-col items-start gap-3 lg:col-span-6">
              <span className="font-mono text-xs font-semibold uppercase tracking-wider text-fg-muted">
                01 · {t("roles.donorHeading")}
              </span>
              <h3 className="font-display text-2xl font-bold tracking-tight text-fg">
                {t("roles.donorCopy")}
              </h3>
              <ul className="flex flex-col gap-1.5 text-sm text-fg-muted">
                <li>— {t("roles.donorDetail1")}</li>
                <li>— {t("roles.donorDetail2")}</li>
                <li>— {t("roles.donorDetail3")}</li>
              </ul>
              <Link
                href="/dashboard?role=donor"
                className="mt-1 inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-ink bg-turmeric px-4 py-2 text-sm font-semibold text-ink hover:bg-[#e3a314]"
              >
                {t("ctaDonor")}
              </Link>
            </div>
            <div className="flex min-w-0 flex-col gap-2 lg:col-span-6">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs uppercase text-fg-muted">
                  QuantityLedger
                </span>
                <StatusBadge variant="demo" label={tCommon("demoBadge")} />
              </div>
              <QuantityLedger
                posted={18}
                requested={12}
                allocated={12}
                collected={0}
                unit="kg"
              />
            </div>
          </div>

          {/* Layout B: NGO ruled editorial block + transparent match weights */}
          <div className="grid gap-6 border-y-[1.5px] border-border-strong py-6 lg:grid-cols-12 lg:items-start">
            <div className="flex min-w-0 flex-col items-start gap-3 border-l-4 border-turmeric pl-4 lg:col-span-7">
              <span className="font-mono text-xs font-semibold uppercase tracking-wider text-fg-muted">
                02 · {t("roles.ngoHeading")}
              </span>
              <h3 className="font-display text-2xl font-bold tracking-tight text-fg">
                {t("roles.ngoCopy")}
              </h3>
              <ul className="flex flex-col gap-1.5 text-sm text-fg-muted">
                <li>— {t("roles.ngoDetail1")}</li>
                <li>— {t("roles.ngoDetail2")}</li>
                <li>— {t("roles.ngoDetail3")}</li>
              </ul>
              <Link
                href="/dashboard?role=ngo"
                className="mt-1 inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-border-strong bg-bg-raised px-4 py-2 text-sm font-semibold text-fg hover:bg-bg-sunk"
              >
                {t("ctaNgo")}
              </Link>
            </div>

            <div className="flex min-w-0 flex-col gap-2.5 rounded-[2px] border border-border-strong bg-bg-sunk p-4 lg:col-span-5">
              <span className="font-mono text-xs uppercase text-fg-muted">
                MatchReasons · weights v1
              </span>
              {matchWeights.map((w) => (
                <div key={w.label} className="flex flex-col gap-1 text-xs">
                  <div className="flex justify-between font-mono">
                    <span className="text-fg">{w.label}</span>
                    <span className="tabular-nums text-fg-muted">{w.pct}%</span>
                  </div>
                  <div className="h-2 w-full rounded-[2px] border border-border-strong bg-bg-raised">
                    <div
                      className="h-full bg-fg"
                      style={{ width: `${w.pct * 2.5}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Layout C: Volunteer sunk dispatch strip + HandoverStub preview */}
          <div className="grid gap-6 rounded-[2px] border-[1.5px] border-border-strong bg-bg-sunk p-6 lg:grid-cols-12 lg:items-center">
            <div className="order-2 min-w-0 lg:order-1 lg:col-span-5">
              <HandoverStub
                stage="pickup"
                code="482910"
                ticketCode="RB-DEMO-104"
                counterpartyLabel="DEMO Kitchen Nashik"
                expiresAtLabel="Single-use · 15 min window"
              />
            </div>
            <div className="order-1 flex min-w-0 flex-col items-start gap-3 lg:order-2 lg:col-span-7">
              <span className="font-mono text-xs font-semibold uppercase tracking-wider text-fg-muted">
                03 · {t("roles.volunteerHeading")}
              </span>
              <h3 className="font-display text-2xl font-bold tracking-tight text-fg">
                {t("roles.volunteerCopy")}
              </h3>
              <ul className="flex flex-col gap-1.5 text-sm text-fg-muted">
                <li>— {t("roles.volunteerDetail1")}</li>
                <li>— {t("roles.volunteerDetail2")}</li>
                <li>— {t("roles.volunteerDetail3")}</li>
              </ul>
              <Link
                href="/dashboard?role=volunteer"
                className="mt-1 inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] border-border-strong bg-bg-raised px-4 py-2 text-sm font-semibold text-fg hover:bg-bg"
              >
                {t("ctaVolunteer")}
              </Link>
            </div>
          </div>
        </section>
      </main>

      {/* 5. Honest Footer */}
      <footer className="border-t-[1.5px] border-border-strong bg-bg-sunk">
        <div className="mx-auto flex max-w-[1200px] flex-wrap items-center justify-between gap-4 px-4 py-6 text-sm sm:px-6">
          <div className="flex flex-col gap-1">
            <p className="font-medium text-fg">{t("footerStatus")}</p>
            <p className="text-xs text-fg-muted">{t("footerHonesty")}</p>
          </div>
          <div className="flex flex-wrap items-center gap-4 text-xs">
            <Link
              href="/login"
              className="inline-flex min-h-11 items-center font-semibold text-fg underline underline-offset-4"
            >
              {tCommon("signIn")}
            </Link>
            <Link
              href="/dashboard?role=donor"
              className="inline-flex min-h-11 items-center font-medium text-fg-muted underline underline-offset-4 hover:text-fg"
            >
              {t("ctaDonor")}
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
