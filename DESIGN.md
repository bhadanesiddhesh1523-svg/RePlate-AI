# DESIGN.md — The Dispatch Desk

Last updated: 2026-12-21 · Applies to every UI phase. Do not substitute tokens, fonts, or components without updating this file first.

## 1. Thesis
RescueBite coordinates something perishable, so the visual truth of the product is **time**. The hero element is a clock, not a leaf or a heart. Every donation is a **Rescue Ticket**, like a kitchen docket with a countdown. Every screen answers two questions: *what is running out of time?* and *who needs to act?*

**Mark:** a ticket silhouette with a circular bite taken from one corner. **Wordmark:** "RescueBite" in the display face, with "AI" as a small mono tag. **Tagline:** *Every Meal Matters.*

## 2. Anti-slop strategy
Slop is defaults chosen by nobody. Counter it with one strong idea (ticket + clock), a locked token set, hand-specified components, real or honestly-labelled content, a banned list, and a screenshot review after every UI phase.

## 3. Color
```css
:root {
  --paper:       #F4EFE4; /* page background */
  --paper-sunk:  #EBE4D4; /* wells, table stripes */
  --ink:         #17140F; /* primary text and borders */
  --ink-soft:    #4A443A; /* secondary text */
  --rule:        #CFC6B2; /* hairlines */
  --turmeric:    #F2B01E; /* brand highlight; ink text on top */
  --chili:       #C8381E; /* critical only */
  --leaf:        #2E6B4A; /* rescued / confirmed status only */
  --night:       #1A1712; /* ops / admin surface */
  --night-raised:#26221B;
}
/* Semantic layer — components use these, never raw palette values */
:root, [data-surface="paper"] {
  --bg: var(--paper); --bg-raised: #FBF8F1; --bg-sunk: var(--paper-sunk);
  --fg: var(--ink); --fg-muted: var(--ink-soft);
  --border: color-mix(in srgb, var(--ink) 15%, transparent);
  --border-strong: var(--ink);
  --accent: var(--turmeric); --danger: var(--chili); --success: var(--leaf);
}
[data-surface="night"] {
  --bg: var(--night); --bg-raised: var(--night-raised); --bg-sunk: #120F0B;
  --fg: var(--paper); --fg-muted: #BDB5A3;
  --border: color-mix(in srgb, var(--paper) 18%, transparent);
  --border-strong: var(--paper);
}
```
Rules: green is a **status** color, never a brand wash. Turmeric covers at most ~8% of a screen. Chili is for critical states and incidents only. All text/background pairs must be verified by a contrast script in CI (≥ 4.5:1 body, ≥ 3:1 large text and UI components). Hex values are starting points; adjust only if the script fails, and record the change here.

Tailwind mapping (Tailwind v4 CSS-first syntax shown; the assistant must confirm against the installed version): expose the semantic tokens through `@theme` so utilities such as `bg-bg`, `text-fg`, `border-border` exist.

## 4. Typography
| Role | Face | Use |
|---|---|---|
| Display | Bricolage Grotesque, 700–800, tight tracking | Headlines, ticket titles |
| Body | IBM Plex Sans | UI text, paragraphs |
| Data | IBM Plex Mono, tabular numerals | Ticket codes, quantities, countdowns, timestamps |
| Devanagari | Noto Sans Devanagari | Hindi and Marathi; line-height ≥ 1.6; correct `lang` attributes |

Scale: 12 / 14 / 16 / 18 / 22 / 28 / 40 / 64 / 96. Body never below 16 on mobile. Load via `next/font`; confirm each face and its Devanagari/Latin subsets are available at build time and report any substitution instead of swapping silently. Leave room for longer Hindi/Marathi strings in every component.

## 5. Shape, spacing, surfaces
- 4 px base; spacing steps 4/8/12/16/24/40/64/96. 12-column grid; public max width 1200.
- Radius: **2 px** (tickets, tables), **6 px** (inputs, buttons), pill only for status badges.
- Borders: 1 px at 15% for containers; 1.5 px solid ink for tickets.
- No blurred shadows, glassmorphism, or gradients. Ticket hover = 2 px lift with a flat `0 2px 0 var(--ink)` edge.
- Optional paper grain: SVG noise at 3–4% opacity, `pointer-events: none`, disabled under `prefers-reduced-transparency`/print.

## 6. Signature components
**RescueTicket.** Perforated side notches (CSS mask), mono ticket code, donor name, food title in display type, quantity chip, diet marker, RescueClock, "window closes 9:40 PM IST · 2 h 10 m left", coarse pickup area, one primary action. Props: `ticketCode, donorName, title, quantity{value,unit}, diet, urgencyLevel, windowEndsAt, areaLabel, status, actions, isDemo`. States: default, hover, focus, selected, closed/disabled, skeleton, demo (visible DEMO stamp).

**RescueClock.** Segmented bar. `urgency_level` comes from the **backend**, so UI and server never disagree.
| Level | Rule (initial, configurable) | Fill | Icon | Label |
|---|---|---|---|---|
| Open | > 50% of window left and > 90 min | solid ink | clock | Open |
| Tight | ≤ 50% or ≤ 90 min left | turmeric, dotted pattern | hourglass | Tight |
| Critical | ≤ 20% or ≤ 30 min left | chili, diagonal hatch | triangle-alert | Critical |
| Closed | past deadline | empty outline, struck label | lock | Closed |
Display countdown uses the API's `server_time` to compute a clock offset; the device clock is never trusted. Updates every 30 s. Width animates on mount only.

**QuantityLedger.** Four fixed columns: `Posted · Requested · Allocated · Collected` (Distributed appears only when recipient confirmation exists). Never summed, renamed, or converted to "meals".

**FoodJourney.** Vertical receipt-style chain with mono timestamps, actor, dotted leaders: Listed → Requested → Allocated → Picked up → Dropped.

**HandoverStub.** Tear-off stub with QR plus 6-digit code. Pickup stub is shown to the donor; drop-off stub to the NGO; the volunteer scans or enters it.

**DispatchBoard.** Dense, table-first, row-level clocks, sticky header, full keyboard navigation. Dark `night` surface by default for admin/ops.

**MatchReasons.** "Why this match" list with factor bars from real backend values (urgency, distance, quantity fit, compatibility, capacity) and the scoring-weights version.

**StatusBadge.** Text + icon + pattern; never color alone.

**Language switch.** `EN · हिं · मरा` in the top bar.

## 7. Layout
- **Desktop:** left sidebar + top bar + main. **Tablet:** collapsible sidebar. **Mobile:** compact header, bottom nav with four items, primary action in thumb reach, tickets stacked.
- **Dashboards** lead with **"Needs action now"**, a queue sorted by clock, followed by a slim QuantityLedger strip. No KPI-card walls, no decorative charts.

## 8. Landing page
1. **Hero** (asymmetric): left-aligned display headline; at right a cropped stack of three DEMO tickets with ticking clocks.
2. **How a rescue runs:** horizontal five-stop timeline.
3. **What we refuse to do:** the trust section.
4. **Roles:** donor / NGO / volunteer blocks, each with a different layout.
5. **Footer:** honest pilot status.

### Copy (English draft; Hindi/Marathi need native review)
- **H1 (default):** "Food has a deadline. We keep track of it." Alternatives: "Cooked today. Needed tonight. Moved in time." / "Every meal on the clock."
- **Sub:** "RescueBite AI helps restaurants, canteens and caterers hand surplus food to verified NGOs through volunteers, with every step recorded."
- **CTAs:** "List surplus food" · "Find food to collect" · "Volunteer for pickups".
- **How a rescue runs:** 1 *List* — the donor declares what, how much, and the last time it should be eaten. 2 *Match* — eligible nearby NGOs are ranked by urgency, distance and fit, with reasons shown. 3 *Accept* — a person confirms the allocation; quantities can be split. 4 *Collect* — a volunteer picks up and both sides confirm with a code. 5 *Deliver* — drop-off is confirmed and the record is kept.
- **What we refuse to do:** We never judge food from a photo. AI drafts; people decide. Deadlines are declared by the donor and enforced by the system. Exact addresses appear only after a request is accepted. We don't claim impact we haven't measured.
- **Roles:** Donors — "List what you have, set the deadline, let eligible NGOs respond." NGOs — "See what's available nearby, request only what you can use, plan the pickup." Volunteers — "Get a clear task: where, when, and what to confirm."
- **Footer:** "Pilot in preparation — Nashik. Demo data shown. No partner is listed until they have agreed and been verified."

## 9. Voice
Plain, specific, operational. No hype words, no emoji.
| Slop | RescueBite |
|---|---|
| "Revolutionizing food rescue with AI" | "Food has a deadline. We keep track of it." |
| "Oops! Something went wrong" | "Couldn't save the listing. Your draft is kept. Try again." |
| "No data yet 🌱" | "No donations need action right now." |
| "AI-verified fresh" | never written |
Every message states what happened and what the user can do next.

## 10. Motion, icons, imagery
- **Motion:** 120–200 ms ease-out. No parallax, scroll-jacking, or bounce. Respect `prefers-reduced-motion`.
- **Icons:** one set (Lucide, already used by shadcn) at one stroke width, beside functional labels only. Verify icon names at build time.
- **Imagery:** no stock photos, no AI-generated food photos. Use the developer's own photographs or typographic and ticket illustration. No fake logos, testimonials, or stats.

## 11. Accessibility
Visible focus ring (2 px ink + 2 px turmeric) · 44 px touch targets · status = text + icon + pattern · errors linked to fields · full keyboard flows · no horizontal overflow at 375 px · correct `lang` on Devanagari text · reduced-motion respected.

## 12. Banned list
Inter or Geist as display face · centered hero + three equal cards · purple/blue gradients or blobs · glassmorphism · icon-in-circle grids · emoji bullets · "Revolutionizing / Seamless / Empower / Unlock" copy · invented metrics · uniform `rounded-2xl` · stacked drop shadows · stock hands-and-hearts imagery · KPI-card walls with decorative charts · a single green wash everywhere.

## 13. Design done (every UI phase)
Screenshots at 375 / 768 / 1280 · axe-core clean · contrast script passes · banned-list audit · **squint test**: the clock and the primary action are still the first things you notice.
