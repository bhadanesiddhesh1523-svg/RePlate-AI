# Phase 1B — Design foundation (the anti-slop phase)

Docs to read: `docs/DESIGN.md` (completely), `docs/adr/0009`.

```
Read docs/DESIGN.md completely. Implement the design foundation only, with no backend data.
1. Tokens: the palette and semantic tokens from DESIGN.md mapped into the Tailwind theme; the paper surface plus the "night" ops surface.
2. Fonts via next/font: Bricolage Grotesque (display), IBM Plex Sans (body), IBM Plex Mono (data), Noto Sans Devanagari. Confirm each is available; report any substitution instead of silently swapping.
3. Base styles: type scale, spacing, 2px/6px radii, focus ring, reduced-motion handling.
4. Build these with DEMO data: RescueTicket (perforated edges), RescueClock (four levels with text + icon + pattern), StatusBadge, QuantityLedger, FoodJourney, HandoverStub, buttons, inputs, and empty/loading/error states written in the DESIGN.md voice.
5. A dev-only /styleguide route showing every component and state, plus a palette table with computed contrast ratios.
6. Playwright screenshots at 375, 768, and 1280; an axe-core run; a banned-list audit; a contrast script wired into CI.
Do not use gradients, glassmorphism, or icon-in-circle grids. Do not start Phase 2.
Gate: /styleguide matches DESIGN.md; contrast passes; no horizontal overflow at 375px; the clock is the first thing you notice on a ticket.
```
