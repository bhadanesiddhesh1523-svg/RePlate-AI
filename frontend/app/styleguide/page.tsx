import { notFound } from "next/navigation";
import { FoodJourney, type JourneyStep } from "@/components/rescue/food-journey";
import { HandoverStub } from "@/components/rescue/handover-stub";
import { QuantityLedger } from "@/components/rescue/quantity-ledger";
import { RescueClock } from "@/components/rescue/rescue-clock";
import { RescueTicket } from "@/components/rescue/rescue-ticket";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/state-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import { contrastRatio, DESIGN_CONTRAST_PAIRS } from "@/lib/contrast";

const DEMO_SERVER_TIME = "2026-12-21T13:00:00.000Z";
const DEMO_STARTS_AT = "2026-12-21T11:00:00.000Z";

const DEMO_JOURNEY: JourneyStep[] = [
  { stage: "Listed", timestamp: "16:30 IST", actor: "Demo Kitchen Nashik", completed: true },
  { stage: "Requested", timestamp: "16:42 IST", actor: "Demo Shelter Trust", completed: true },
  { stage: "Allocated", timestamp: "16:48 IST", actor: "Donor confirmed", completed: true },
  { stage: "Picked up", timestamp: "17:15 IST", actor: "Volunteer R. Deshmukh", completed: true },
  { stage: "Dropped", timestamp: "Pending", actor: "Demo Shelter Trust", completed: false },
];

export default function StyleguidePage() {
  if (process.env.NODE_ENV === "production") {
    notFound();
  }

  return (
    <main className="mx-auto flex max-w-[1200px] flex-col gap-12 px-4 py-10 sm:px-6">
      <header className="flex flex-col gap-2 border-b-[1.5px] border-border-strong pb-6">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge variant="demo" label="DEV STYLEGUIDE" />
          <span className="font-mono text-xs text-fg-muted">
            docs/DESIGN.md · The Dispatch Desk
          </span>
        </div>
        <h1 className="font-display text-4xl font-extrabold tracking-tight">
          RescueBite <span className="font-mono text-lg font-semibold">AI</span> — Design Foundation
        </h1>
        <p className="max-w-prose text-base text-fg-muted">
          Every Meal Matters. All specimens below use DEMO data only.
        </p>
      </header>

      {/* 1. Palette & Contrast Table */}
      <section aria-labelledby="palette-heading" className="flex flex-col gap-4">
        <h2 id="palette-heading" className="font-display text-2xl font-bold tracking-tight">
          1. Color Tokens &amp; Computed Contrast
        </h2>
        <div
          tabIndex={0}
          role="region"
          aria-label="Color contrast table"
          className="overflow-x-auto rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised"
        >
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-border bg-bg-sunk text-xs uppercase tracking-wider text-fg-muted">
                <th className="px-3 py-2">Pair</th>
                <th className="px-3 py-2">Surface</th>
                <th className="px-3 py-2">Foreground</th>
                <th className="px-3 py-2">Background</th>
                <th className="px-3 py-2">Ratio</th>
                <th className="px-3 py-2">WCAG AA</th>
              </tr>
            </thead>
            <tbody>
              {DESIGN_CONTRAST_PAIRS.map((pair) => {
                const ratio = contrastRatio(pair.fgHex, pair.bgHex);
                const passes = ratio >= pair.requiredRatio;
                return (
                  <tr key={pair.name} className="border-b border-border last:border-b-0">
                    <td className="px-3 py-2 font-medium">{pair.name}</td>
                    <td className="px-3 py-2 font-mono text-xs">{pair.surface}</td>
                    <td className="px-3 py-2 font-mono text-xs">
                      <span
                        className="mr-2 inline-block h-3 w-3 rounded-[2px] border border-border-strong align-middle"
                        style={{ backgroundColor: pair.fgHex }}
                      />
                      {pair.fgName} ({pair.fgHex})
                    </td>
                    <td className="px-3 py-2 font-mono text-xs">
                      <span
                        className="mr-2 inline-block h-3 w-3 rounded-[2px] border border-border-strong align-middle"
                        style={{ backgroundColor: pair.bgHex }}
                      />
                      {pair.bgName} ({pair.bgHex})
                    </td>
                    <td className="px-3 py-2 font-mono font-semibold tabular-nums">
                      {ratio.toFixed(2)}:1
                    </td>
                    <td className="px-3 py-2">
                      <StatusBadge
                        variant={passes ? "confirmed" : "critical"}
                        label={passes ? "PASS" : "FAIL"}
                      />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* 2. Typography */}
      <section aria-labelledby="type-heading" className="flex flex-col gap-4">
        <h2 id="type-heading" className="font-display text-2xl font-bold tracking-tight">
          2. Typography &amp; Devanagari
        </h2>
        <div className="grid gap-4 md:grid-cols-2">
          <div className="flex flex-col gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-5">
            <span className="font-mono text-xs uppercase text-fg-muted">
              Display · Bricolage Grotesque 700/800
            </span>
            <p className="font-display text-4xl font-extrabold tracking-tight">
              Food has a deadline. We keep track of it.
            </p>
            <span className="font-mono text-xs uppercase text-fg-muted">
              Body · IBM Plex Sans · Data · IBM Plex Mono
            </span>
            <p className="text-base">
              Surplus trays declared at <span className="font-mono tabular-nums">18:30 IST</span> ·{" "}
              <span className="font-mono tabular-nums font-semibold">24 kg</span> available.
            </p>
          </div>
          <div className="flex flex-col gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-5">
            <span className="font-mono text-xs uppercase text-fg-muted">
              Devanagari · Noto Sans Devanagari (hi / mr)
            </span>
            <p lang="hi" className="text-base">
              हर भोजन मायने रखता है। अतिरिक्त भोजन समय सीमा से पहले सत्यापित संस्थाओं तक पहुँचाएँ।
            </p>
            <p lang="mr" className="text-base">
              प्रत्येक जेवण महत्त्वाचे आहे. अतिरिक्त अन्न वेळ संपण्यापूर्वी नोंदणीकृत संस्थांपर्यंत पोहोचवा.
            </p>
          </div>
        </div>
      </section>

      {/* 3. RescueClock & StatusBadge */}
      <section aria-labelledby="clock-heading" className="flex flex-col gap-4">
        <h2 id="clock-heading" className="font-display text-2xl font-bold tracking-tight">
          3. RescueClock (4 Levels) &amp; StatusBadge
        </h2>
        <div className="grid gap-4 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-5 md:grid-cols-2">
          <RescueClock
            urgencyLevel="open"
            windowStartsAt={DEMO_STARTS_AT}
            windowEndsAt="2026-12-21T16:10:00.000Z"
            serverTime={DEMO_SERVER_TIME}
          />
          <RescueClock
            urgencyLevel="tight"
            windowStartsAt={DEMO_STARTS_AT}
            windowEndsAt="2026-12-21T14:15:00.000Z"
            serverTime={DEMO_SERVER_TIME}
          />
          <RescueClock
            urgencyLevel="critical"
            windowStartsAt={DEMO_STARTS_AT}
            windowEndsAt="2026-12-21T13:20:00.000Z"
            serverTime={DEMO_SERVER_TIME}
          />
          <RescueClock
            urgencyLevel="closed"
            windowStartsAt={DEMO_STARTS_AT}
            windowEndsAt="2026-12-21T12:30:00.000Z"
            serverTime={DEMO_SERVER_TIME}
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <StatusBadge variant="open" label="Open" />
          <StatusBadge variant="tight" label="Tight" />
          <StatusBadge variant="critical" label="Critical" />
          <StatusBadge variant="closed" label="Closed" />
          <StatusBadge variant="confirmed" label="Confirmed" />
          <StatusBadge variant="draft" label="Draft" />
          <StatusBadge variant="demo" label="DEMO" />
        </div>
      </section>

      {/* 4. RescueTicket */}
      <section aria-labelledby="ticket-heading" className="flex flex-col gap-4">
        <h2 id="ticket-heading" className="font-display text-2xl font-bold tracking-tight">
          4. RescueTicket States
        </h2>
        <div className="grid gap-5 md:grid-cols-2">
          <RescueTicket
            ticketCode="RB-DEMO-104"
            donorName="Demo Catering Hall · College Road"
            title="Steamed rice & dal tadka (sealed steel cambros)"
            quantity={{ value: 18, unit: "kg" }}
            diet="Veg"
            urgencyLevel="tight"
            windowStartsAt={DEMO_STARTS_AT}
            windowEndsAt="2026-12-21T14:15:00.000Z"
            serverTime={DEMO_SERVER_TIME}
            areaLabel="College Road, Nashik (~1 km)"
            status={{ variant: "tight", label: "Tight" }}
            isDemo
            actions={<Button size="sm">Request pickup</Button>}
          />
          <RescueTicket
            ticketCode="RB-DEMO-109"
            donorName="Demo Hotel Kitchen · Panchavati"
            title="Mixed chapatis & vegetable sabzi"
            quantity={{ value: 9, unit: "kg" }}
            diet="Veg"
            urgencyLevel="critical"
            windowStartsAt={DEMO_STARTS_AT}
            windowEndsAt="2026-12-21T13:20:00.000Z"
            serverTime={DEMO_SERVER_TIME}
            areaLabel="Panchavati, Nashik (~1 km)"
            status={{ variant: "critical", label: "Critical" }}
            isDemo
            selected
            actions={<Button variant="danger" size="sm">Accept now</Button>}
          />
          <RescueTicket
            ticketCode="RB-DEMO-092"
            donorName="Demo Canteen · Satpur"
            title="Packed vegetable pulao trays"
            quantity={{ value: 12, unit: "kg" }}
            diet="Veg"
            urgencyLevel="closed"
            windowStartsAt={DEMO_STARTS_AT}
            windowEndsAt="2026-12-21T12:30:00.000Z"
            serverTime={DEMO_SERVER_TIME}
            areaLabel="Satpur, Nashik (~1 km)"
            status={{ variant: "closed", label: "Closed" }}
            isDemo
            disabled
          />
          <RescueTicket
            ticketCode=""
            donorName=""
            title=""
            quantity={{ value: 0, unit: "kg" }}
            diet="Veg"
            urgencyLevel="open"
            windowEndsAt={DEMO_SERVER_TIME}
            areaLabel=""
            status={{ variant: "open", label: "Open" }}
            skeleton
          />
        </div>
      </section>

      {/* 5. QuantityLedger, FoodJourney, HandoverStub */}
      <section aria-labelledby="ledger-heading" className="flex flex-col gap-4">
        <h2 id="ledger-heading" className="font-display text-2xl font-bold tracking-tight">
          5. QuantityLedger, FoodJourney &amp; HandoverStub
        </h2>
        <QuantityLedger
          posted={25}
          requested={20}
          allocated={18}
          collected={18}
          unit="kg"
          label="Paper surface quantity ledger"
        />
        <div className="grid gap-5 md:grid-cols-2">
          <FoodJourney steps={DEMO_JOURNEY} />
          <HandoverStub
            stage="pickup"
            code="482910"
            ticketCode="RB-DEMO-104"
            counterpartyLabel="Demo Catering Hall · College Road"
            expiresAtLabel="Valid 15 min · single use"
          />
        </div>
      </section>

      {/* 6. Controls & Operational Voice States */}
      <section aria-labelledby="controls-heading" className="flex flex-col gap-4">
        <h2 id="controls-heading" className="font-display text-2xl font-bold tracking-tight">
          6. Buttons, Inputs &amp; Empty / Loading / Error States
        </h2>
        <div className="flex flex-wrap gap-3">
          <Button variant="primary">Publish listing</Button>
          <Button variant="secondary">Save draft</Button>
          <Button variant="danger">Cancel allocation</Button>
          <Button variant="ghost">View ledger</Button>
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          <Input
            label="Prepared quantity (kg)"
            placeholder="e.g. 15"
            helperText="Enter net food weight excluding containers."
          />
          <Input
            label="Last-consumption time (IST)"
            defaultValue="21:30"
            error="Last-consumption time must be after pickup window ends."
          />
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          <EmptyState />
          <LoadingState />
          <ErrorState />
        </div>
      </section>

      {/* 7. Night Ops Surface */}
      <section
        data-surface="night"
        aria-labelledby="night-heading"
        className="flex flex-col gap-5 rounded-[2px] border-[1.5px] border-ink bg-bg p-6 text-fg"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="night-heading" className="font-display text-2xl font-bold tracking-tight">
            7. Night Ops Surface (Admin / Dispatch)
          </h2>
          <StatusBadge variant="demo" label="NIGHT SURFACE" />
        </div>
        <QuantityLedger
          posted={40}
          requested={35}
          allocated={30}
          collected={18}
          distributed={18}
          unit="kg"
          label="Night surface quantity ledger"
        />
        <div className="grid gap-5 md:grid-cols-2">
          <RescueTicket
            ticketCode="RB-OPS-201"
            donorName="Demo Banquet · Gangapur Road"
            title="Curd rice & sambar containers"
            quantity={{ value: 14, unit: "kg" }}
            diet="Veg"
            urgencyLevel="critical"
            windowStartsAt={DEMO_STARTS_AT}
            windowEndsAt="2026-12-21T13:20:00.000Z"
            serverTime={DEMO_SERVER_TIME}
            areaLabel="Gangapur Road, Nashik (~1 km)"
            status={{ variant: "critical", label: "Critical" }}
            isDemo
            actions={<Button size="sm">Assign volunteer</Button>}
          />
          <HandoverStub
            stage="dropoff"
            code="739204"
            ticketCode="RB-OPS-201"
            counterpartyLabel="Demo Shelter Trust · Nashik"
            expiresAtLabel="Valid 15 min · single use"
          />
        </div>
      </section>
    </main>
  );
}
