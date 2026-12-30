# PRODUCT.md — RescueBite AI

Last updated: 2026-12-21 · Status: specification (pre-build)

## 1. Positioning
**One line:** RescueBite AI helps food donors, verified NGOs, and volunteers coordinate surplus-food collection and redistribution with deadline-aware matching and traceable handovers.

**Primary value:** reduce coordination friction and improve the chance that eligible surplus food is collected and distributed within its declared usable window.

**Do not position as:** an AI that certifies freshness, a replacement for FSSAI, a guaranteed hunger or food-waste solution, or the first/only food donation platform. Listing and charity notification already exist elsewhere; the differentiation hypotheses below are unvalidated.

## 2. Differentiation hypotheses (to validate, not claim)
| Hypothesis | Validation |
|---|---|
| A rescue queue ordered by declared deadline helps operators act first on what matters | Compare with current manual prioritization |
| Partial allocation lets one listing serve several NGOs without over-allocating | Concurrency and allocation tests; pilot observation |
| Escalation recovers stalled donations | Measure unclaimed / failed-pickup rate |
| A recorded food journey improves traceability and dispute resolution | Audit completeness vs. user burden |
| Marathi/Hindi/English assisted entry reduces form friction | Completion time and correction rate |
| Visible match reasons build NGO trust | Trust and acceptance testing |

## 3. Personas
**Donor (restaurant, hotel, canteen, caterer, event organizer).** Needs: list quickly, declare quantity and last-consumption time, reach eligible nearby recipients, confirm handover, see history. Pain: time pressure, repetitive entry, uncertainty about pickup, scattered calls and messages, no single record.

**NGO / food recovery organization.** Needs: discover suitable food, filter by distance/category/quantity, request a partial quantity, plan pickup, keep records, report receipt. Pain: uncertain availability, quantity/category mismatch, travel time, limited volunteer capacity.

**Volunteer.** Needs: assigned pickups, clear instructions, collection time, safe handover confirmation, directions. Pain: unclear pickup details, last-minute cancellations, privacy-sensitive addresses, several tasks at once.

**Admin / operator.** Needs: verify organizations, investigate incidents, moderate listings, configure escalation, audit the workflow, watch system health. Pain: fake accounts, disputes, safety issues, incomplete records, noisy alerts.

## 4. Scope
**In (MVP):** responsive web app; four roles; Google sign-in + app session; organization profiles and admin verification; listing, browse, request, allocate, cancel; deadline-aware status and expiry automation; location-aware search; volunteer assignment and delivery; OTP/QR handover; notifications; audit trail; Groq-assisted (optional) drafting and help; analytics from verified records; en/hi/mr UI.

**Out (initially):** native mobile apps; payments or food sales; guaranteed live GPS; automated legal/FSSAI approval; AI freshness/contamination/edibility judgment; autonomous allocation; ERP integrations; nationwide logistics; production ML forecasting before enough quality history exists.

## 5. Prioritization (MoSCoW)
- **Must:** role-based login; org verification queue; donation create/edit with structured food details; browse/filter; NGO request; donor/admin accept with atomic allocation; deadline/status enforcement; volunteer assignment; pickup/drop-off confirmation; audit log; in-app + email notifications; responsive dashboards; en/hi/mr UI strings.
- **Should:** map view; OTP/QR verification; urgency-aware matching with visible reasons; rescue escalation; Groq listing assistant and help chat.
- **Could:** demand forecasting (baseline); route optimization; semantic search (pgvector); anomaly signals; web push; richer analytics.
- **Won't (now):** AI freshness detection; autonomous allocation; payments; blockchain; microservices; native app.

## 6. Listing form fields
Final required/optional status must be confirmed after legal and stakeholder review.

| Field | Publish requirement | Notes |
|---|---|---|
| Food name | Required | Short, plain |
| Description | Optional | AI may draft; donor confirms |
| Category | Required | Controlled list |
| Diet type | Required | veg / non-veg / egg / mixed / unknown |
| Quantity + unit | Required | kg, portion, plate, litre, piece, pack |
| Preparation date/time | Required for prepared food | Donor-declared |
| Declared last date/time for consumption (or product expiry) | Required | Donor-declared; never AI-set |
| Pickup window (start/end) | Required | End must be ≤ declared deadline |
| Pickup address | Required | Defaults to org address; exact address hidden until acceptance |
| Storage / handling declaration | Required | Checkbox set + free text |
| Allergens | Required as "known list" or "unknown" | Never inferred |
| Packaged-food label details | Required if packaged | Do not obscure original label |
| Photos | Optional | Not used for any safety decision |
| Donor declaration + terms | Required | Text in `SAFETY_AND_COMPLIANCE.md` |

Missing values are stored as `unknown / not supplied` and shown that way. AI-suggested values are never saved as confirmed facts.

## 7. Pages
- **Public:** landing, how it works, safety and process, sign in, `/demo` (labelled demo data), case study.
- **Donor:** overview, create donation, active donations, requests, completed, organization profile.
- **NGO:** overview, available food (map/list), donation details, my requests, allocations, pickup planning, history.
- **Volunteer:** assigned tasks, task detail, pickup instructions, handover verification, history, availability.
- **Admin:** overview, verification queue, users, donations, deliveries, incidents, audit logs, escalation and scoring configuration.

## 8. Metric definitions
Use distinct labels; never merge them.
- **Posted:** total quantity on published listings.
- **Requested:** sum of requested quantity on non-cancelled requests (non-binding interest).
- **Allocated:** sum of quantity on active allocations (reserved, confirmed, collected, distributed).
- **Collected:** quantity on allocations with a verified pickup.
- **Distributed:** quantity confirmed received/distributed by the NGO. Shown only if recipient confirmation exists.
- **At risk:** published listings with `urgency_level` of tight/critical and unallocated quantity.
- **Failed/cancelled pickups; organizations awaiting verification.**

Do not display "meals served", "food saved", or "CO2 avoided" without a documented method and source data.

## 9. Research hypotheses and success metrics
H1: structured + AI-assisted listing reduces completion time vs. a blank form. H2: deadline-aware ranking shortens time-to-claim for urgent listings. H3: partial allocation raises the share of quantity allocated. H4: reminders and escalation reduce failed pickups. H5: match explanations improve NGO trust. These are hypotheses, not results.

Metrics: listing completion rate; median listing time; field-correction rate after AI draft; publish→first request time; share of listings accepted before deadline; share of allocated quantity actually collected; pickup failure/cancellation rate; request→pickup time; verification completion rate; incidents reported; task success and usability feedback. Usability sample of 5–10 users is a convenience sample, not statistically representative.

## 10. Glossary
**Rescue window:** time from publish to pickup end. **Declared deadline:** donor-declared last consumption time. **Reservation:** time-boxed hold created on accept. **Ticket code:** short human-readable listing id (`RB-7K2Q`). **Urgency level:** server-computed open / tight / critical / closed.

## 11. Demo dataset (labelled DEMO everywhere; seed script blocked in production)
| Org (fictional) | Listing | Qty | Window (relative to now) | State |
|---|---|---|---|---|
| DEMO Canteen A | Dal rice | 40 portions | closes +2 h | Open |
| DEMO Hotel B | Mixed veg curry | 18 kg | closes +50 min | Tight |
| DEMO Caterer C | Chapati | 120 pcs | closes +25 min | Critical |
| DEMO Canteen A | Poha | 30 portions | 40% allocated | Partial |
| DEMO Hotel B | Packaged biscuits | 60 packs | closes +1 day | Open |
| DEMO Caterer C | Fruit platter | 10 kg | closed 1 h ago | Expired |
| DEMO Event D | Paneer rolls | 25 pcs | under review | Incident review |
| DEMO Canteen E | Khichdi | 35 portions | collected | Closed |

Also seed: 3 DEMO NGOs (different diets, capacities, radii), 4 DEMO volunteers, 1 DEMO admin, and one request in each state.
