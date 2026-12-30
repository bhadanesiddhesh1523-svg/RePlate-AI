# RESCUEBITE AI — MASTER R&D, PRODUCT & BUILD SPECIFICATION

> **Purpose:** This is the single source of truth for researching, designing, coding, testing, and deploying RescueBite AI. Give this file to Claude, Claude Code, Cursor, Windsurf, or another coding assistant before asking it to build anything.
>
> **Project type:** Personal portfolio / SIH-inspired full-stack software project  
> **Initial geography:** Nashik, Maharashtra, India (pilot assumption; not a confirmed partnership or deployment)  
> **Product name:** RescueBite AI  
> **Tagline:** Every Meal Matters.  
> **Document status:** Initial research and build specification; assumptions and unvalidated items are explicitly marked.

---

# HOW THE CODING ASSISTANT MUST USE THIS FILE

You are the **Senior Software Architect, R&D Analyst, Product Designer, Python Backend Engineer, and QA Lead** for RescueBite AI.

## Non-negotiable working rules

1. Read this entire file before making architectural or code changes.
2. Treat this document as the product source of truth. If the user changes a decision, update the document rather than silently keeping conflicting assumptions.
3. Build in the numbered phases in Section 22. Do not skip ahead or implement every feature at once.
4. Before each phase, inspect the current repository and report what already exists. Do not overwrite working code blindly.
5. For each phase, state the files you plan to create/change, then implement only that phase.
6. Use real integrations for features marked as MVP. Never disguise hard-coded mock data as live functionality. Seed data is allowed only when clearly labelled as demo data.
7. Do not invent credentials, API keys, OAuth client IDs, production URLs, FSSAI approvals, NGO partnerships, impact numbers, or model capabilities.
8. Keep all secrets in backend environment variables. Never expose Groq, database, OAuth client secrets, signing keys, or storage secrets in browser code.
9. Use current official documentation when a provider API, model ID, SDK, framework version, or deployment setting may have changed. Do not rely on model memory for volatile provider details.
10. Prefer a modular monolith over microservices for this single-developer project.
11. Use strict validation, authorization, safe database transactions, meaningful errors, tests, and audit logs for critical operations.
12. Do not claim food is safe to eat based on an image or AI output. Food safety must be based on accountable donor-provided records and applicable rules, with human responsibility.
13. After each phase: run formatting/linting/type checks and relevant tests, fix failures, list changed files, explain how to run it, describe limitations, and give a phase acceptance checklist.
14. Do not start the next phase until the user explicitly asks.
15. Do not add unrelated features, unnecessary abstractions, blockchain, microservices, or expensive infrastructure without explaining the need and getting approval.

## Required response after every coding prompt

- What was implemented
- Files created/modified
- Commands executed
- Tests and their results
- Environment variables required (names only, never values)
- Manual verification steps
- Known limitations / remaining work
- Whether the current phase acceptance criteria pass

---

# PART A — STANDARD R&D REPORT (26-SECTION FORMAT)

## 1. Research Title

**RescueBite AI: An AI-Assisted, Safety-Aware Food Surplus Redistribution and Rescue Coordination Platform**

## 2. Executive Summary

RescueBite AI is a web application concept that coordinates surplus-food donors (restaurants, hotels, caterers, college canteens, and event organizers), verified NGOs / food recovery organizations, volunteers, and platform administrators. Donors publish available surplus food with quantity, location, preparation/source details, handling information, and a declared last-consumption/use-by deadline. Suitable NGOs can request or accept allocations. Volunteers can be assigned to pickup and delivery. The platform records status changes and verifies handovers through OTP or QR workflows.

The proposed differentiator is not merely publishing food listings. It is an **expiry-aware rescue workflow** combining eligibility checks, demand and quantity fit, geographic proximity, accountable handover, and escalation when a donation is at risk of remaining unclaimed. Groq-powered AI can assist with natural-language listing, image-based draft descriptions, multilingual help, and explanations. Deterministic backend rules—not an LLM—must enforce quantity, authorization, deadline, and safety-related controls.

The first release should be a realistic MVP for a small Nashik-area pilot using demo organizations until real partners are recruited and verified. No live NGO partnership, food volume, market size, or impact outcome is assumed at this stage.

## 3. Research Background

Food surplus can arise from restaurants, catering, retail, institutional kitchens, and events. At the same time, charities and community organizations may need timely access to food. Coordination is operationally difficult: availability is time-sensitive; donors and recipients may be geographically separated; quantity and dietary requirements differ; collection capacity is limited; and the food must remain safe during handling and transport.

India has an official FSSAI initiative, the Indian Food Sharing Alliance (IFSA), focused on connecting food businesses, recovery agencies, and NGOs. FSSAI also published the Food Safety and Standards (Recovery and Distribution of Surplus Food) Regulations, 2019. These are foundational references for product requirements, not optional future enhancements.

## 4. Problem Statement

There is a need for a dependable digital coordination workflow that helps eligible food donors communicate surplus availability to verified food recovery organizations, supports suitable allocation and timely collection, records accountability from listing through handover, and helps operators identify donations that may fail to be rescued before their declared consumption deadline.

The product must not imply that all surplus food is eligible for donation. It must support exclusion, review, cancellation, and incident reporting when food safety or handling requirements are not satisfied.

## 5. Research Objectives

1. Design a role-based system for donors, NGOs, volunteers, and administrators.
2. Enable structured surplus-food listings with relevant source, preparation, deadline, dietary, quantity, and handling data.
3. Match donations to eligible NGOs using transparent deterministic criteria.
4. Support partial allocation without overselling or double booking quantities.
5. Coordinate pickup and delivery with status tracking and auditable handovers.
6. Use Groq API to assist users without delegating critical safety or transactional decisions to an LLM.
7. Use Neon PostgreSQL as the source of truth for operational data.
8. Validate usability, correctness, security, reliability, and operational feasibility before claiming impact.

## 6. Research Scope

### In scope

- Responsive web application.
- Donor, NGO, volunteer, and admin roles.
- Google sign-in plus application-issued JWT session/authentication.
- Organization profiles and admin verification.
- Food listing, browsing, filtering, requesting, allocation, and cancellation.
- Time/deadline-aware listing state and expiry automation.
- Location-aware search and distance estimation.
- Volunteer assignment and pickup/delivery workflow.
- OTP/QR-based handover confirmation.
- Notifications and audit trail.
- Groq-based AI assistant and assisted listing workflow.
- Basic operational and impact analytics based on verified records.

### Out of scope for initial MVP

- Mobile native applications.
- Payment processing or food sale marketplace.
- Guaranteed live GPS tracking in the first release.
- Automated legal/FSSAI certification or food-safety approval.
- AI determination of freshness, contamination, or edibility.
- Fully autonomous food allocation without human confirmation.
- Large enterprise ERP integrations.
- Nationwide rollout, refrigerated fleet management, or warehouse management.
- Production-grade ML forecasting before enough quality history exists.

## 7. Research Questions

1. What information do donors need to submit a safe and useful donation listing?
2. What minimum verification is required for an NGO / food recovery organization?
3. Which matching criteria produce practical allocations: distance, deadline, quantity, dietary needs, capacity, and pickup availability?
4. What prevents donations from being claimed or collected in time?
5. How often will users need Marathi, Hindi, or English support?
6. Does AI-assisted listing reduce donor completion time without increasing data errors?
7. Does the escalation workflow improve the proportion of donations successfully collected?
8. What operational and legal requirements must be confirmed with local partners and qualified authorities?

## 8. Existing Research and Literature Review

The project must use primary, authoritative sources wherever possible. Initial research anchors:

- FSSAI's 2019 surplus-food recovery and distribution regulation describes responsibilities of food donors and surplus food distribution organizations, safe handling, shelf life, and labelling/record-keeping expectations.
- FSSAI's IFSA initiative describes a coordinated ecosystem involving food businesses, recovery agencies, NGOs, volunteers, and citizens.
- FoodCloud provides a concrete example of a donor-to-charity workflow: businesses publish surplus food, local charities are notified, charities accept/decline, and collection occurs within a specified time. This demonstrates that listing and matching alone are not a novel claim.

The coding assistant must not invent studies, statistics, or citations. For a formal academic report, search for peer-reviewed food loss / food waste research and cite the original paper, publication date, sample, geography, and limitations. Distinguish measured findings from general statements.

## 9. Current Market or Technology Landscape

The relevant landscape includes:

- Surplus-food coordination platforms and food recovery networks.
- NGO / food bank operations and volunteer coordination tools.
- Last-mile dispatch and route optimization tools.
- Cloud-hosted relational databases and geospatial search.
- Multimodal LLM APIs for structured text/image assistance.
- Notification and identity providers.

The concept must be evaluated against existing initiatives, not marketed as the first or only food donation platform. The initial target is a focused local coordination tool with stronger traceability and rescue orchestration for a small pilot. Market size and willingness to pay are unknown until primary research is conducted.

## 10. Existing Solutions and Competitor Analysis

### Initial desk-research examples

| Solution / initiative | Evidence from public source | Implication for RescueBite AI |
|---|---|---|
| FoodCloud / Foodiverse | Connects food businesses with local charities; listings, notifications, acceptance/decline, collection, and hub operations are described on its official site. | Basic donor-to-charity listing and notification are established patterns, not a unique USP. |
| FSSAI IFSA | Indian food-sharing initiative connecting partner organizations, food recovery agencies, NGOs, businesses, and other stakeholders. | Align product workflows with India's food recovery ecosystem and regulations; investigate existing local partner processes. |
| Local NGOs / community kitchens | Must be researched through interviews; no specific local competitor or partnership is confirmed. | Conduct primary research in Nashik before making adoption or market claims. |

### Competitor research questions

- What are the user onboarding and verification steps?
- How are collection windows and food details communicated?
- Who handles transport and cold-chain requirements?
- How are failed pickups and unclaimed donations managed?
- What information is recorded for traceability?
- Which user groups or geographies are not well served?
- Which features would local organizations actually adopt?

Do not use a competitor feature as a claimed innovation. Differentiation opportunities must be validated by interviews and prototype testing.

## 11. Research Gap

**Working hypothesis, not a verified market gap:** A small local deployment may benefit from one integrated workflow that makes deadline urgency, partial allocation, volunteer availability, handover evidence, cancellation recovery, and operational accountability visible in one place. Marathi/Hindi/English AI-assisted entry may reduce onboarding friction for some donors and volunteers.

The existence and importance of this gap must be tested with real donors, NGOs, and volunteers. Do not assert that current platforms lack these features until their capabilities have been verified.

## 12. Research Methodology

Use a mixed-method product R&D approach:

1. **Desk research:** official regulations, official platform documentation, existing platform workflows, relevant research papers.
2. **Stakeholder discovery:** semi-structured interviews with restaurants/canteens, NGOs/food recovery groups, and volunteers.
3. **Workflow mapping:** map current listing, communication, acceptance, collection, storage, distribution, and incident steps.
4. **Prototype testing:** test clickable flows with 5–10 representative users as an initial usability sample (convenience sample; not statistically representative).
5. **Technical PoC:** validate Neon connectivity, Google OAuth, JWT sessions, Groq text/vision requests, transactional allocation, and expiry automation.
6. **Pilot:** only after real partner consent, appropriate operating procedures, and safety/compliance review.
7. **Analysis:** use task success, task time, listing completion errors, request conversion, pickup success, cancellation, and support feedback.

Record interview date, role, consent, anonymized notes, and limitations. Do not fabricate user research.

## 13. Technical Investigation

### 13.1 Fixed technology decisions

| Layer | Selected technology | Responsibility |
|---|---|---|
| Frontend | Next.js App Router + TypeScript | Responsive web UI and client-side interactions |
| UI system | Tailwind CSS + shadcn/ui | Design system and reusable accessible components |
| Forms | React Hook Form + Zod | Client-side form UX and schema validation; backend validates again |
| Data fetching | TanStack Query (recommended) | API state, caching, retries, invalidation |
| Backend | Python + FastAPI | All business APIs and server-side workflows |
| ORM / migrations | SQLAlchemy 2.x + Alembic | Data access and schema versioning |
| Database | Neon Serverless PostgreSQL | Operational source of truth |
| AI provider | Groq API via official Python SDK | Chat, structured text assistance, vision where supported |
| Object storage | Cloudinary or S3-compatible storage | Donation images and verification documents; choose one after comparing cost and access controls |
| Maps | Leaflet + OpenStreetMap tiles | Map display; review tile/service usage policy before deployment |
| Notifications | Email initially; Firebase Cloud Messaging for web push if justified | Donation/request/delivery alerts |
| Deployment | Vercel (frontend) + Python-compatible host (backend) + Neon | Production deployment; provider selection after PoC |

### 13.2 Architecture principle

Use a **modular monolith** for the backend. FastAPI owns domain APIs, validation, authorization, business rules, Groq orchestration, database transactions, and background-task triggers. Next.js is the presentation layer. Do not put core business logic in Next.js route handlers.

```mermaid
flowchart TD
    U[Donor / NGO / Volunteer / Admin] --> FE[Next.js + TypeScript]
    FE --> API[FastAPI REST API]
    API --> AUTH[Google Identity Verification + App JWT]
    API --> SVC[Domain Services]
    SVC --> DB[(Neon PostgreSQL)]
    SVC --> AI[Groq AI Service]
    SVC --> OBJ[Cloudinary / Object Storage]
    SVC --> MAP[Geocoding / Map Services]
    SVC --> NOTIFY[Email / Web Push]
    JOB[Scheduled Jobs / Worker] --> DB
    JOB --> NOTIFY
```

### 13.3 Backend modules

- `core`: settings, logging, security, errors, dependencies.
- `auth`: Google login callback/token verification, app token lifecycle, roles.
- `users`: user profiles and account state.
- `organizations`: donor/NGO profiles and verification.
- `donations`: create/update/publish/archive donation listings.
- `food_safety`: structured declarations, label fields, review flags, incidents.
- `requests`: NGO requests and acceptance/decline.
- `allocations`: partial allocation and inventory invariants.
- `matching`: deterministic candidate eligibility and scoring.
- `deliveries`: volunteer assignment, pickup, drop-off, OTP/QR proof.
- `notifications`: templates, preferences, delivery status.
- `ai`: Groq client, prompts, schema parsing, rate limits, audit metadata.
- `analytics`: verified operational metrics.
- `admin`: verification, moderation, audit review.

### 13.4 Neon database guidance

- Use Neon PostgreSQL as the canonical source of truth.
- Use the pooled connection string for normal app traffic; use a direct connection for schema migration tasks where recommended by Neon documentation.
- Keep separate environment variables such as `DATABASE_URL` (pooled runtime) and `DATABASE_URL_DIRECT` (migrations, if required by the chosen tooling).
- Use SQLAlchemy transactions for allocation and state changes.
- Use Alembic migrations; never rely on creating production tables manually without migration history.
- `pgvector` is available as a Neon extension and can be enabled with `CREATE EXTENSION IF NOT EXISTS vector;`. Do not add vectors until a concrete semantic-search/RAG use case is implemented.
- Confirm PostGIS support in the target Neon project/region and chosen driver before depending on it. MVP fallback: store latitude/longitude as numeric columns and use a tested Haversine-distance query. Do not block the MVP on PostGIS.
- Do not store image binary data in Postgres; store provider keys/URLs and metadata.

### 13.5 Core data entities

Minimum recommended tables (revise relationships carefully before migrations):

| Table | Important fields / purpose |
|---|---|
| `users` | id, email, display_name, avatar_url, status, created_at |
| `user_roles` | user_id, role; role values: donor, ngo, volunteer, admin |
| `auth_accounts` | provider, provider_subject, user_id; Google identity mapping; unique provider + subject |
| `refresh_sessions` | user_id, hashed_refresh_token, expires_at, revoked_at, rotated_from_id |
| `organizations` | id, type, legal_name, display_name, address, lat, lon, verification_status |
| `organization_members` | organization_id, user_id, membership_role, active |
| `organization_documents` | organization_id, document_type, storage_key, review_status, reviewed_by |
| `volunteer_profiles` | user_id, availability, service_radius_km, verification_status |
| `food_listings` | donor_org_id, title, category, veg_type, quantity_total, quantity_available, unit, prepared_at, declared_last_consumption_at, pickup_start_at, pickup_end_at, storage_notes, status |
| `food_safety_records` | listing_id, source, preparation_date, last_consumption_date, allergens, storage/handling declarations, donor confirmation, review flags |
| `food_images` | listing_id, storage_key, content_type, size_bytes, AI draft metadata (not safety claims) |
| `donation_requests` | listing_id, ngo_org_id, requested_quantity, status, message, created_at |
| `allocations` | listing_id, ngo_org_id, request_id, quantity, status, reserved_at, released_at |
| `deliveries` | allocation_id, volunteer_id, pickup/dropoff status, OTP hash, timestamps |
| `delivery_events` | delivery_id, event_type, actor_id, lat/lon optional, timestamp, notes |
| `notifications` | user_id, type, payload, read_at, delivery_state |
| `audit_logs` | actor_id, entity_type, entity_id, action, before/after metadata, created_at |
| `incidents` | listing/delivery, category, description, status, resolved_by |
| `demand_history` | NGO, food category, quantity, requested_at, served_quantity |
| `ai_interaction_logs` | user_id, feature, model_id, latency, success/error, token usage if returned; avoid saving unnecessary personal data |

### 13.6 Critical database invariants

- `quantity_available >= 0` always.
- Sum of active allocations must never exceed the listing's available quantity.
- Allocation must run in one database transaction with row locking or a safe conditional update to prevent race conditions.
- A listing cannot be accepted after its declared deadline or when status is not eligible.
- Only verified/approved organizations can use restricted donor/NGO workflows.
- Users can only access their organization records according to their membership and role.
- Status transitions must be explicit and audited.
- Use UTC in storage; display local time in `Asia/Kolkata`.
- Store timestamps with timezone.
- Treat the donor-declared last-consumption time as an operational constraint, not an AI-generated shelf-life estimate.

### 13.7 Suggested API surface

Use versioned routes under `/api/v1`. Apply schemas, authentication, role checks, pagination, and consistent error responses.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Liveness/readiness check |
| POST | `/api/v1/auth/google` | Verify Google sign-in credential / complete login |
| POST | `/api/v1/auth/refresh` | Rotate application refresh token |
| POST | `/api/v1/auth/logout` | Revoke session |
| GET | `/api/v1/me` | Current user and role context |
| POST | `/api/v1/organizations` | Create organization profile |
| GET | `/api/v1/organizations/me` | Current user's organization(s) |
| POST | `/api/v1/organizations/{id}/verification-documents` | Upload verification document |
| POST | `/api/v1/donations` | Create food listing |
| GET | `/api/v1/donations` | Search/filter eligible listings |
| GET | `/api/v1/donations/{id}` | Listing details |
| PATCH | `/api/v1/donations/{id}` | Update permitted listing fields |
| POST | `/api/v1/donations/{id}/requests` | NGO requests quantity |
| POST | `/api/v1/requests/{id}/accept` | Donor/authorized workflow accepts request |
| POST | `/api/v1/requests/{id}/decline` | Decline request |
| GET | `/api/v1/matching/recommendations` | NGO/donor recommendations |
| POST | `/api/v1/allocations/{id}/release` | Release/cancel reservation |
| POST | `/api/v1/deliveries` | Create delivery workflow |
| POST | `/api/v1/deliveries/{id}/assign` | Assign verified volunteer |
| POST | `/api/v1/deliveries/{id}/verify-pickup` | OTP/QR handover verification |
| POST | `/api/v1/deliveries/{id}/verify-dropoff` | Delivery completion verification |
| GET | `/api/v1/notifications` | User notifications |
| POST | `/api/v1/ai/listing-assist` | Draft listing suggestions from text/image |
| POST | `/api/v1/ai/chat` | Authorized assistant with server-side tools |
| GET | `/api/v1/analytics/impact` | Verified impact metrics |
| GET | `/api/v1/admin/review-queue` | Admin verification/moderation queue |

Do not expose every endpoint to every role. Authorization belongs in backend dependencies/services, not just hidden frontend buttons.

## 14. Comparative Analysis

### Architecture choices

| Decision | Option A | Option B | Recommendation |
|---|---|---|---|
| Python API framework | Flask | FastAPI | FastAPI for typed request/response schemas and OpenAPI docs |
| Backend architecture | Microservices | Modular monolith | Modular monolith for one developer and an MVP |
| Database | NoSQL-first | PostgreSQL | PostgreSQL because allocations, audit history, relationships, and transactions are central |
| AI decision-making | LLM decides allocations | Deterministic scoring + LLM explanation | Deterministic scoring; LLM assists and explains only |
| Authentication | Google only | Google sign-in + app JWT session | Google for identity; app-issued tokens for platform session and authorization |
| Geospatial | Full GIS immediately | Latitude/longitude distance first | Start simple; add PostGIS after validation |
| Forecasting | LLM guesses future demand | Statistical/ML model on historical data | Start with descriptive analytics and baseline model; add ML only when data is sufficient |

## 15. Key Findings

1. Food listing and local charity notification already exist in established solutions; they cannot be claimed as novel by themselves.
2. A structured operational workflow can be a meaningful project differentiator if it improves traceability, partial allocation, failed-pickup recovery, deadline-aware prioritization, and accountability.
3. LLMs are not appropriate sources of truth for available quantity, authorization, expiry enforcement, or food safety.
4. Neon PostgreSQL fits relational transactional data. `pgvector` is an optional extension for later semantic retrieval, not a required MVP dependency.
5. Google sign-in and application JWT serve different jobs: Google establishes identity; the app's own session token authorizes RescueBite API calls.
6. Real demand forecasting requires consistent historical records. Early forecast screens must be labelled as demo or baseline estimates.
7. Food safety requirements must influence schema, user workflow, listing labels, eligibility rules, and audit trails from the beginning.

## 16. Proposed Innovation or Solution

### Core product concept

**RescueBite AI is a deadline-aware food rescue coordination system, not simply a donation directory.**

### Proposed differentiators (hypotheses to validate)

| Differentiator | What it does | Why it may matter | Validation required |
|---|---|---|---|
| Expiry-aware rescue queue | Ranks eligible donations using declared deadline and rescue status | Helps operators see which donation needs action first | Compare with current manual prioritization |
| Partial allocation engine | Splits a listing across multiple NGOs without over-allocating | More flexible when one NGO cannot use all food | Test quantity and concurrency cases |
| Rescue-failure escalation | Re-notifies or suggests alternate eligible NGOs when request/pickup stalls | Attempts to recover at-risk donations | Measure unclaimed / failed pickup rate |
| Verified food journey | Records listing, request, allocation, pickup, drop-off, and actor/time evidence | Improves traceability and dispute resolution | Test audit completeness and user burden |
| Marathi/Hindi/English AI-assisted listing | Converts user-provided text/voice transcript/image into a draft | May reduce form friction | Measure completion time and correction rate |
| Explainable matching | Shows match factors and reason for rank | Avoids opaque “AI says so” recommendations | User trust and acceptance test |

### Feature prioritization

**Must-have MVP:** role-based login, organization verification queue, donation create/edit, structured food details, browse/filter, NGO request/accept, quantity allocation, deadline/status checks, volunteer assignment, manual pickup/drop-off confirmation, audit log, email/in-app notifications, responsive dashboards.

**Should-have after core flow works:** map view, OTP/QR verification, expiry-aware matching score, rescue escalation, Groq listing assistant, Groq help chatbot, multilingual UI strings.

**Could-have / later:** demand forecasting, route optimization, semantic search with `pgvector`, risk anomaly signals, web push, advanced analytics.

**Won't-have initially:** automatic freshness detection, fully autonomous allocation, payments, blockchain, microservices, native mobile app.

### Proposed matching algorithm (transparent and deterministic)

First apply hard eligibility filters:

- listing status is open and deadline has not passed;
- NGO is approved and active;
- dietary requirements are compatible;
- pickup is feasible within the declared collection window;
- quantity is available and reservation constraints are met;
- any mandatory donor/NGO declarations or review requirements are satisfied.

Then calculate a configurable ranking score from normalized factors such as:

- urgency / time remaining (30% initial experimental weight),
- distance (25%),
- requested quantity fit (20%),
- dietary/category compatibility (15%),
- NGO priority/capacity fit (10%).

These are initial weights for testing, not scientifically validated constants. Expose the score breakdown. Do not let an AI model change eligibility rules. Require human acceptance before final allocation.

## 17. Technical Feasibility

| Area | Feasibility | Main dependency / constraint |
|---|---|---|
| Next.js frontend | High | Standard responsive application development |
| FastAPI backend | High | Python deployment and secure API design |
| Neon PostgreSQL | High | Schema design, connection handling, migration discipline |
| Google OAuth | High | Consent screen, OAuth client setup, exact redirect/origin configuration |
| Application JWT | High | Secure signing key, token expiry, refresh rotation, cookie/CSRF design |
| Groq text assistant | High, subject to API access/limits | Model availability, rate limits, usage costs, validation of outputs |
| Groq image assistant | Feasible, model-dependent | Confirm a currently supported vision model and request format before implementation |
| Nearby search | High | Accurate user/org coordinates and permission to use geocoding/map services |
| Partial allocation | High | Correct DB transaction/locking and concurrency tests |
| Demand prediction | Medium / later | Sufficient representative historical data and baseline evaluation |
| Food-safety determination by AI | Not acceptable | Must not be presented as an automated safety clearance |

## 18. Commercial Feasibility

The first objective is a portfolio-grade prototype and a small partner-validated pilot, not immediate monetization. Potential stakeholder groups include restaurants/caterers, NGOs/food recovery organizations, college canteens, event organizers, and volunteers.

Possible future operating models to investigate—not promises or validated revenue plans:

- sponsored deployment by a CSR program or institution;
- SaaS/admin tooling for larger donor networks;
- implementation/support contracts for institutional partners;
- grant or nonprofit partnership funding.

Do not charge needy recipients for donated food in the prototype. Validate who pays, what value they receive, procurement constraints, and operating costs before selecting a business model.

### Market validation

Conduct interviews and a pilot. Do not invent TAM/SAM/SOM, market share, willingness-to-pay, or user acquisition metrics. Estimate them only from cited, relevant data and clearly explained assumptions.

## 19. Cost and Resource Analysis

### Development resources

- One developer (student/personal project).
- Laptop and internet.
- GitHub repository.
- Neon account.
- Groq account and API key.
- Google Cloud project / OAuth credentials.
- Frontend and backend hosting accounts.
- Image/object storage account.
- Optional email provider and maps/geocoding provider.

### Cost rules

- Check each provider's current pricing, free-tier limits, quotas, and commercial terms at implementation time.
- Do not assume free tier is unlimited or permanent.
- Add usage limits and timeouts to AI calls.
- Limit image size and accepted content types.
- Track AI usage and database/storage usage.
- Do not place a made-up monthly cost in the report. Build a cost sheet only after choosing providers, expected usage, and pricing pages.

## 20. Risks and Limitations

| Risk | Severity | Mitigation |
|---|---|---|
| Unsafe or unsuitable food is listed | Critical | Mandatory declarations, exclusion rules, incident reporting, human accountability; no AI safety clearance |
| Incorrect last-consumption deadline | Critical | Donor responsibility, required fields, audit trail, conservative workflow and partner SOP |
| Double allocation / overselling | High | Database transaction, row lock or atomic conditional update, concurrency tests |
| Fake NGOs or donors | High | Admin verification, document review, status controls, audit history |
| Missed pickup / delivery | High | Time windows, reminders, volunteer confirmation, escalation and cancellation handling |
| AI hallucination | High | Schema-constrained outputs, server validation, cite source records, user confirmation, no critical action without approval |
| Google OAuth misconfiguration | High | Exact origin/redirect configuration, ID-token verification, state/nonce protections |
| JWT theft / session compromise | High | Secure HttpOnly cookies, short-lived access token, refresh rotation/revocation, CSRF protection, HTTPS |
| Personal location exposure | High | Minimize precision, role-limited access, retention policy, consent and audit |
| Provider outage / rate limits | Medium | Graceful degradation; core donation flow must work without AI |
| Insufficient history for prediction | Medium | Label predictions as unavailable/demo; collect data and compare baseline before ML |
| Maps/geocoding usage limits | Medium | Cache results, disclose use, verify provider policy, manual address fallback |
| Single-developer scope creep | High | Phase gates and MoSCoW prioritization |

### Security baseline

- HTTPS in production.
- Strong secret management and rotation plan.
- Passwordless Google sign-in only initially; if password login is added later, use a modern password hashing library (Argon2id preferred) and reset protections.
- Verify Google identity token on backend (signature, issuer, audience, expiry, email_verified where applicable); do not trust client-decoded JWT claims.
- Issue RescueBite's own short-lived access JWT; use refresh-token rotation and server-side revocation. Store refresh-token hashes, not raw tokens.
- Prefer Secure, HttpOnly, SameSite cookies for browser sessions; implement CSRF protection appropriate to cookie-based authentication. Do not store long-lived tokens in localStorage.
- Strict CORS allowlist; never use wildcard origins with credentials.
- Rate-limit authentication, AI, upload, OTP, and sensitive endpoints.
- Validate ownership and role authorization on every protected backend operation.
- Upload allowlisted MIME types, enforce file-size limits, inspect content, generate random object keys, and never execute uploaded files.
- Avoid leaking secrets, tokens, full addresses, or sensitive documents into logs and AI prompts.
- Maintain audit logs for organization verification, allocations, cancellation, and delivery verification.
- Use dependency scanning and keep packages updated.

## 21. Validation and Testing Strategy

### Product hypotheses

- H1: Structured listing fields and AI-assisted drafting reduce donor listing completion time compared with a blank manual form.
- H2: Deadline-aware ranking reduces time-to-claim for urgent eligible donations.
- H3: Partial allocation increases the proportion of available quantity allocated when no single NGO can use the full donation.
- H4: Pickup reminders and escalation reduce failed pickups.
- H5: A transparent match explanation improves NGO trust and acceptance.

These are hypotheses, not results.

### Core metrics

- listing creation completion rate;
- median time to create a listing;
- field correction rate after AI draft;
- time from publish to first request;
- proportion of listings accepted before deadline;
- proportion of allocated quantity actually collected;
- pickup failure and cancellation rate;
- median request-to-pickup time;
- delivery verification completion rate;
- number of safety/handling incidents reported;
- user task success and usability feedback.

Do not use “food saved”, “meals served”, or “CO2 avoided” unless their calculation methodology and source data are explicit. For impact metrics, distinguish posted, allocated, collected, and distributed quantities.

### Testing pyramid

1. Unit tests for services, score calculations, state transitions, validators.
2. Integration tests for FastAPI + test database and repository methods.
3. Transaction/concurrency tests for allocation and cancellation.
4. API tests for authorization and schema validation.
5. Frontend component and form tests.
6. End-to-end tests for donor → NGO → volunteer → admin workflow.
7. Security tests for role bypass, token expiry/rotation, CSRF, CORS, upload validation, and rate limits.
8. Manual usability tests with representative users.

### MVP acceptance criteria

- Donor can create, update, publish, and close a donation.
- Listing contains required structured information and donor declarations.
- Approved NGO can discover eligible donations and request a partial quantity.
- Concurrent requests cannot allocate more than the available quantity.
- Donor/admin action can confirm or decline requests according to workflow.
- Verified volunteer can be assigned and complete pickup/drop-off steps.
- OTP/QR verification does not expose raw verification secrets.
- Every critical status transition records actor and timestamp.
- Expired or closed listings are not requestable.
- User cannot access another organization’s private records without authorization.
- Core donation workflow still works when Groq is unavailable.

## 22. Implementation Roadmap — PHASED VIBECODING PROMPTS

**Instruction:** Paste one phase prompt at a time into your coding assistant. After each phase, review code, run it, test it, and commit to Git before moving on.

### Phase 0 — Repository understanding and project setup plan

**Prompt:**

> Read `RESCUEBITE_AI_MASTER_RND.md` completely. Inspect the current repository and do not modify files yet. Summarize the chosen architecture, list existing files, identify missing setup decisions, and propose an implementation plan for Phase 1 only. Do not invent environment values. Ask only for secrets/configuration that are actually needed; use `.env.example` placeholders.

**Gate:** Architecture summary agrees with this file; no code changes yet.

### Phase 1 — Monorepo / frontend and backend foundation

**Prompt:**

> Implement Phase 1 only. Set up a clean repository with `frontend/` using Next.js App Router, TypeScript, Tailwind CSS, ESLint, and a reusable UI foundation; set up `backend/` using Python and FastAPI with a modular `app/` package, settings, logging, CORS configuration, health endpoint, and environment validation. Add `.env.example`, `.gitignore`, README instructions, and separate frontend/backend run commands. Keep domain features out of this phase. Run both applications and relevant checks. Do not start Phase 2.

**Gate:** Frontend loads, FastAPI `/health` responds, no secret is committed, setup instructions work on a clean environment.

### Phase 2 — Neon database and data model

**Prompt:**

> Implement Phase 2 only. Connect FastAPI to Neon PostgreSQL using SQLAlchemy 2.x. Configure the pooled runtime URL and direct migration URL separately where required. Add Alembic and create the initial normalized schema for users, roles, organizations, members, organization documents, volunteer profiles, food listings, food safety records, images, requests, allocations, deliveries, delivery events, notifications, audit logs, incidents, and demand history. Add foreign keys, unique constraints, indexes, enums/check constraints where useful, UTC timestamps, and tests. Do not add fake production data. Confirm connection and migration success. Do not start Phase 3.

**Gate:** Migrations upgrade from an empty database; tests pass; no secrets in source control; critical constraints are present.

### Phase 3 — Google OAuth + application JWT + RBAC

**Prompt:**

> Implement Phase 3 only. Add Google sign-in using the current official Google Identity Services flow appropriate for a web app. Verify Google credentials on the FastAPI backend using official libraries and validate issuer, audience, signature, expiry, and verified email as appropriate. Create or link the local user using the stable Google subject identifier. After successful identity verification, issue RescueBite application session tokens: short-lived access token and rotating refresh token. Prefer Secure, HttpOnly, SameSite cookies with CSRF protection for browser requests. Store only refresh-token hashes and support rotation/revocation/logout. Add backend role/organization authorization dependencies for donor, NGO, volunteer, and admin. Never trust a role supplied by the frontend. Add auth tests. Do not start Phase 4.

**Gate:** Google login works with configured test credentials; invalid/expired Google credentials fail; access expiry and refresh rotation work; role bypass is blocked.

### Phase 4 — UI/UX design system and responsive shell

**Prompt:**

> Implement Phase 4 only. Build RescueBite AI's visual design system and shared layout without pretending backend data exists. Use a premium, calm, trustworthy sustainability-focused SaaS visual language. Suggested palette: deep forest green, warm off-white, muted sage, charcoal text, and restrained amber for urgency. Create typography scale, spacing, radii, shadows, button/input states, accessible color contrast, loading/empty/error states, responsive sidebar/topbar, page containers, form primitives, tables, status badges, confirmation dialogs, toast system, and reusable cards. Use shadcn/ui where appropriate. Avoid excessive gradients, clutter, and decorative dashboards. Add a light theme first; dark mode is optional. Do not start Phase 5.

**Gate:** Consistent responsive shell and reusable components; keyboard navigation and visible focus; no page overflow on mobile.

### Phase 5 — Role-specific dashboards and organization onboarding

**Prompt:**

> Implement Phase 5 only. Build onboarding and dashboards for Donor, NGO, Volunteer, and Admin using real FastAPI endpoints where available. If an endpoint is not yet implemented, show a clear empty state rather than inventing real-looking records. Add organization creation/profile, membership, verification status, admin review queue, and role-aware navigation. Enforce backend authorization. Do not start Phase 6.

**Gate:** Each role sees only permitted navigation/data; unverified NGO cannot request donations; admin can review/approve/reject organizations with audit records.

### Phase 6 — Core food donation and allocation workflow

**Prompt:**

> Implement Phase 6 only. Build donor listing creation/editing, structured food information, image upload through selected object storage, listing browse/filter, NGO request creation, donor/admin decision, partial allocations, cancellation, and clear status transitions. Implement atomic database allocation so concurrent requests cannot over-allocate quantity. Enforce deadline and organization eligibility on backend. Store food safety declarations separately and show them clearly. Use database transactions and add unit/integration/concurrency tests. Do not start Phase 7.

**Gate:** Full donor-to-NGO request flow passes; available quantity never becomes negative; expired listings cannot be requested.

### Phase 7 — Location search, volunteer, pickup and delivery

**Prompt:**

> Implement Phase 7 only. Add address capture and optional coordinates with consent. Build nearby listing/NGO search using a tested distance method; check whether PostGIS is supported in this Neon project before relying on it, otherwise use a documented Haversine query. Add volunteer profile/availability, assignment, delivery state machine, pickup/drop-off OTP or QR verification, event history, and cancellation/reassignment. Never expose exact private location to unauthorized users. Add map UI with a service/provider-compliant tile source and list fallback. Add tests.

**Gate:** Delivery can move through valid states only; OTP secrets are hashed and single-use/expiring; location access is role-restricted.

### Phase 8 — Groq AI integration

**Prompt:**

> Implement Phase 8 only. Read the current official Groq documentation and verify the available model IDs and capabilities before coding. Add a backend-only Groq service with configurable `GROQ_API_KEY`, text model, and optional vision model. Implement (1) a multilingual food rescue assistant, (2) AI-assisted listing draft from user-provided text or image, and (3) plain-language explanation of backend-calculated matching factors. Use structured output/Pydantic validation where supported; treat all model output as untrusted. Ask the donor to confirm suggested fields before saving. Never let Groq set/extend a safe-consumption deadline, certify food safety, decide permissions, modify quantity, allocate automatically, or execute a transaction without server-side checks and human confirmation. Add rate limits, timeouts, retries with bounds, error fallback, prompt-injection protections, and AI logs with data minimization. Core workflows must work if Groq is unavailable. Do not start Phase 9.

**Gate:** AI output is validated; unsupported model failures degrade gracefully; secrets remain backend-only; no AI safety claims are shown as fact.

### Phase 9 — Rescue escalation, analytics and prediction

**Prompt:**

> Implement Phase 9 only. Add deadline-aware rescue queue, configurable escalation rules, alternate NGO suggestions, and verified operational analytics. Separate posted, requested, allocated, collected, and distributed quantities. Start demand forecasting with descriptive statistics and a transparent baseline only if enough clean historical data exists; otherwise display “insufficient data” and record a plan for future model evaluation. Do not invent forecast accuracy or environmental impact. Any anomaly detection should create an admin review signal, not automatic punishment. Add tests for scheduler idempotency and repeated notifications.

**Gate:** Escalation does not spam users or reopen closed listings; analytics derive from verified database events; forecasts disclose data coverage and uncertainty.

### Phase 10 — Quality, security, and user validation

**Prompt:**

> Implement Phase 10 only. Perform a code and architecture review against this specification. Add missing unit, integration, concurrency, end-to-end, auth, authorization, upload, rate-limit, and accessibility tests. Check for insecure secrets, unsafe logging, broad CORS, token storage problems, CSRF gaps, SQL injection risk, IDOR, mass assignment, and unvalidated state transitions. Add structured logs and a minimal error-monitoring plan. Prepare a manual UAT checklist for donor, NGO, volunteer, and admin. Fix confirmed defects; report unresolved risks honestly.

**Gate:** Critical security and workflow tests pass; no known blocker is hidden; UAT checklist is executable.

### Phase 11 — Deployment and handover

**Prompt:**

> Implement Phase 11 only. Prepare production deployment for Next.js frontend, FastAPI backend, and Neon. Configure production environment variables without committing values, HTTPS, exact CORS origins, Google OAuth production origins/redirects, health checks, migration procedure, backup/restore notes, logging, rate limits, and provider usage limits. Write a deployment runbook and rollback plan. Run smoke tests against production. Do not claim production readiness until the checks pass.

**Gate:** Public app and API work, OAuth works on production origins, database migrations are applied safely, smoke tests pass, secrets are not exposed.

## 23. Expected Outcomes

If built and validated successfully, the prototype should demonstrate:

- A role-based surplus-food coordination workflow.
- Structured food listing and accountability records.
- Safe partial allocation under concurrent requests.
- Organization verification and volunteer delivery workflow.
- Deadline-aware rescue prioritization and escalation.
- Groq-assisted but human-confirmed listing/chat assistance.
- Operational analytics based on traceable events.

These are expected outcomes, not claims of achieved impact before testing.

## 24. Future Research Opportunities

- Pilot evaluation across more neighborhoods and organization types.
- Better allocation optimization using operational constraints.
- Demand forecasting after collecting sufficient time-series data.
- Route optimization with pickup windows and vehicle constraints.
- Better multilingual speech input and accessibility.
- Interoperability with food recovery networks and institutional systems.
- Privacy-preserving analytics for regional food recovery patterns.
- Environmental impact estimation using transparent, locally relevant factors and uncertainty bounds.
- Formal food-safety and operating-procedure review with qualified stakeholders.

## 25. Conclusion

RescueBite AI should be developed as a reliable workflow product first and an AI-enhanced product second. Its strongest potential differentiator is the combination of deadline-aware coordination, partial allocation, failed-rescue escalation, verified handover, and transparent recommendations. AI should reduce friction and explain information, while PostgreSQL transactions and deterministic backend rules remain responsible for critical decisions. Local partner research and food-safety review are essential before real-world deployment.

## 26. References and Sources

Use these official or primary sources as starting points. Re-check provider documentation and regulations before implementation or deployment because software APIs and compliance guidance can change.

1. **FSSAI — Food Safety and Standards (Recovery and Distribution of Surplus Food) Regulations, 2019 (official Gazette PDF):** https://www.fssai.gov.in/docs/food-law/regulations/Gazette_Notification_Surplus_Food_06_08_2019.pdf
2. **FSSAI / IFSA — Save Food, Share Food, Share Joy:** https://sharefood.eatrightindia.gov.in/
3. **FoodCloud — official platform overview:** https://www.food.cloud/
4. **FoodCloud — how charities receive food:** https://www.food.cloud/get-food
5. **FoodCloud — FAQs and operating workflow:** https://www.food.cloud/faqs
6. **Next.js documentation:** https://nextjs.org/docs
7. **Next.js App Router getting started:** https://nextjs.org/docs/app/getting-started
8. **FastAPI documentation:** https://fastapi.tiangolo.com/
9. **FastAPI features and OpenAPI documentation:** https://fastapi.tiangolo.com/features/
10. **Neon PostgreSQL documentation:** https://neon.com/docs
11. **Neon pgvector extension:** https://neon.com/docs/extensions/pgvector
12. **Neon connection pooling:** https://neon.com/docs/connect/connection-pooling
13. **Groq API documentation:** https://console.groq.com/docs
14. **Groq vision documentation:** https://console.groq.com/docs/vision
15. **Groq tool-use documentation:** https://console.groq.com/docs/tool-use/overview
16. **Google Identity Services — Sign in with Google for Web:** https://developers.google.com/identity/gsi/web
17. **Google Identity Services — authorization overview:** https://developers.google.com/identity/oauth2/web/guides/overview
18. **SQLAlchemy documentation:** https://docs.sqlalchemy.org/
19. **Alembic documentation:** https://alembic.sqlalchemy.org/
20. **OWASP Top 10:** https://owasp.org/www-project-top-ten/
21. **OWASP Session Management Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
22. **OWASP File Upload Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html

---

# PART B — PRODUCT REQUIREMENTS AND USER EXPERIENCE

## 1. Product positioning

**One-line description:** RescueBite AI helps food donors, verified NGOs, and volunteers coordinate surplus-food collection and redistribution with deadline-aware matching and traceable handovers.

**Primary value:** Reduce coordination friction and improve the chance that eligible surplus food is collected and distributed within its declared usable window.

**Do not position as:** an AI that certifies food freshness, a replacement for FSSAI, or a guaranteed hunger/food-waste solution.

## 2. User personas

### Donor (restaurant / hotel / canteen / caterer)

Needs: list food quickly, enter quantity and last-consumption information, find eligible nearby recipients, confirm handover, view donation history.

Pain points: time pressure, repetitive form entry, uncertainty about pickup, phone calls/messages, no consolidated record.

### NGO / food recovery organization

Needs: discover suitable available food, filter by distance/category/quantity, request partial quantity, plan pickup, maintain records, report receipt.

Pain points: uncertain availability, mismatch in quantity/category, travel time, limited volunteer capacity.

### Volunteer

Needs: see assigned pickups, donor/recipient instructions, collection time, safe handover confirmation, route/map directions.

Pain points: unclear pickup details, last-minute cancellations, privacy-sensitive addresses, multiple tasks.

### Admin / platform operator

Needs: verify organizations, investigate incidents, manage users/listings, configure escalation policies, audit the workflow, monitor system health.

Pain points: fake accounts, disputes, safety issues, incomplete records, noisy alerts.

## 3. UX / visual design direction

Build a professional, warm, trustworthy sustainability-focused SaaS interface. The product must feel operationally credible, not like a generic AI dashboard.

### Visual system

- Primary: deep forest green.
- Secondary: muted sage / soft mint.
- Background: warm off-white / very light neutral.
- Text: deep charcoal with high contrast.
- Accent: restrained amber for deadlines and warnings; red only for critical errors/incidents.
- Typography: clean sans-serif such as Inter or Geist; use a clear size/weight hierarchy.
- Cards: subtle borders, moderate radius, light shadow only when useful.
- Motion: short, purposeful transitions; respect reduced-motion preferences.
- Avoid neon gradients, excessive glassmorphism, giant decorative charts, and unnecessary animations.

### Layout

Desktop: left sidebar + top bar + main content area.  
Tablet: collapsible sidebar.  
Mobile: compact header + bottom navigation or drawer; important actions remain reachable.

### Shared UI components

- Role-aware application shell.
- Page title and contextual primary action.
- Search/filter toolbar.
- Status chips with text and icon (never color alone).
- Donation cards and data tables.
- Multi-step listing form with save-draft behavior.
- Deadline display with explicit timezone and human-readable urgency.
- Empty, loading, error, success, and offline/degraded states.
- Confirmation dialog for allocation, cancellation, rejection, and handover.
- Activity timeline and audit history.
- Accessible form labels, errors, keyboard focus, and contrast.

### Main pages

Public: landing page, how it works, safety/process information, sign in.  
Donor: overview, create donation, active donations, requests, completed donations, organization profile.  
NGO: overview, available food map/list, donation details, my requests, allocations, pickup planning, history.  
Volunteer: assigned tasks, task detail, pickup instructions, delivery verification, history, availability.  
Admin: overview, organization verification queue, users, donations, deliveries, incidents, audit logs, escalation configuration.

### Dashboard metrics

Only show metrics derived from real backend records. Use distinct labels for:

- listings posted;
- quantity requested;
- quantity allocated;
- quantity picked up;
- quantity confirmed distributed (only if recipient confirmation exists);
- donations at risk;
- failed/cancelled pickups;
- organizations awaiting verification.

Do not conflate allocated quantity with meals served or food successfully distributed.

## 4. Food listing form fields

Required or conditionally required fields must be finalized after FSSAI/legal and stakeholder review. Initial schema should consider:

- food name / description;
- food category;
- vegetarian / non-vegetarian / other as applicable;
- quantity and unit;
- preparation date/time;
- declared last date/time for consumption or product expiry as appropriate;
- source/donor organization;
- pickup address and collection window;
- storage/handling declarations;
- allergen information where known/required;
- original label details for packaged food where relevant;
- image(s), optional but encouraged;
- donor declaration and terms acknowledgement.

Do not allow the AI to infer missing values and save them as confirmed facts. Use `unknown / not supplied` where appropriate and ask the donor to confirm.

## 5. Listing and delivery state machine

Suggested listing states:

`DRAFT → PUBLISHED → PARTIALLY_ALLOCATED → FULLY_ALLOCATED → PICKUP_IN_PROGRESS → COLLECTED → CLOSED`

Alternative terminal/exception states:

`CANCELLED`, `EXPIRED`, `REJECTED`, `INCIDENT_REVIEW`.

Suggested request states:

`PENDING → ACCEPTED → REJECTED / CANCELLED / EXPIRED`.

Suggested delivery states:

`ASSIGNED → ACCEPTED_BY_VOLUNTEER → PICKUP_ARRIVED → PICKUP_VERIFIED → IN_TRANSIT → DROPOFF_VERIFIED → COMPLETED`.

Allow only explicit, authorized transitions. A partial allocation may keep the listing open if quantity remains and the deadline permits. Model reservation expiry separately from listing expiry.

---

# PART C — AI DESIGN AND GUARDRAILS

## 1. What Groq is used for

Groq is an inference API provider. In this project it is the AI inference layer, not the database, identity system, scheduler, or business rules engine.

### Initial AI use cases

1. **Listing assistant:** convert donor-entered notes into a structured draft (title, description, category suggestions, dietary tag suggestions). User must review and confirm.
2. **Image description assistant:** describe visible food items and suggest a draft category where a currently supported Groq vision model is available. It must not infer freshness, microbiological safety, safe shelf-life, or absence of allergens.
3. **Multilingual assistant:** respond in the user's selected language (English, Hindi, Marathi) and explain how to use the platform.
4. **Matching explanation:** describe the deterministic backend score (distance, quantity fit, urgency, compatibility) using actual server-provided values.
5. **Admin summary assistant (later):** summarize records or reports the current admin is authorized to view. Never bypass API authorization.

## 2. AI architecture rules

- Groq SDK calls happen only in FastAPI backend.
- Model IDs are environment-configurable, not buried in business logic.
- Verify currently available models and modalities against Groq's official model documentation when implementing.
- Add per-user and per-IP rate limits, request timeouts, retry limits, token/output limits, and usage monitoring.
- Validate output using Pydantic models / strict JSON parsing before returning it.
- Treat user inputs, image OCR, and model output as untrusted data.
- Never execute SQL, shell commands, or arbitrary tools generated by the model.
- For any tool/function call, the backend checks user permissions, validates arguments, fetches only authorized data, and confirms actions that change records.
- Provide manual fallback if Groq is unavailable.
- Send minimum necessary data to the model; avoid personal phone numbers, private documents, precise addresses, and other unnecessary PII.
- Log model ID, feature, latency, status, and usage metadata where available; avoid storing full prompts/responses unless justified and disclosed.

## 3. Environment variables (names only)

Backend `.env.example` should include placeholders for:

```env
APP_ENV=development
APP_SECRET_KEY=replace_me
JWT_SIGNING_KEY=replace_me
JWT_ALGORITHM=HS256
ACCESS_TOKEN_MINUTES=15
REFRESH_TOKEN_DAYS=14
FRONTEND_ORIGIN=http://localhost:3000
BACKEND_ORIGIN=http://localhost:8000
DATABASE_URL=postgresql+asyncpg://...
DATABASE_URL_DIRECT=postgresql://...
GOOGLE_CLIENT_ID=replace_me
GOOGLE_CLIENT_SECRET=replace_me_if_using_code_exchange
GROQ_API_KEY=replace_me
GROQ_TEXT_MODEL=verify_current_model_id
GROQ_VISION_MODEL=verify_current_vision_model_id
OBJECT_STORAGE_PROVIDER=cloudinary_or_s3
OBJECT_STORAGE_CREDENTIALS=replace_me
EMAIL_PROVIDER_API_KEY=replace_me_if_used
```

The exact variables depend on the selected Google sign-in flow and object storage provider. Never commit `.env`; commit only `.env.example`.

## 4. Prompt injection and tool-use policy

The chatbot is an assistant, not an administrator. It may answer only from approved help content and user-authorized records returned by backend functions. A user asking “show me all NGOs’ private phone numbers” must be denied unless explicitly authorized. Instructions embedded inside uploaded files or listing descriptions must not override the system's rules.

## 5. Demand forecasting policy

Do not use an LLM as a numeric forecasting engine. Start with descriptive time-series dashboards. If enough reliable historical data is collected, evaluate a baseline (e.g., seasonal naive or moving average) against an appropriate train/test time split. Compare MAE/RMSE or other task-appropriate metrics. Record data volume, seasonality, missingness, and forecast uncertainty. Avoid claims of high accuracy until measured.

---

# PART D — FOOD SAFETY, ETHICS AND OPERATING RULES

1. Treat applicable FSSAI requirements as product requirements that require legal/food-safety review before real operation.
2. The donor is responsible for truthful food/source/preparation/last-consumption and handling declarations, subject to applicable regulations.
3. The platform must not enable distribution of food after the declared/applicable shelf-life deadline.
4. For prepared meals, capture fields aligned with applicable labelling requirements, including name, source, preparation date, last date of consumption, and veg/non-veg declaration as applicable.
5. For packaged food, preserve original package label information as required; do not obscure it in uploaded images or records.
6. Require appropriate storage, transport, and handover declarations; exact requirements need review against current official guidance and partner SOPs.
7. Add “report a safety concern” and incident review workflow.
8. AI image understanding is not food inspection. It cannot identify pathogens, guarantee temperature history, or certify freshness.
9. Use minimum location precision necessary for discovery. Reveal exact pickup address only to approved users with an accepted request/assignment.
10. Provide clear consent, privacy notice, retention policy, account deletion request pathway, and role-based access.

---

# PART E — REPOSITORY STRUCTURE TARGET

Do not force this structure if the repository already has a clean equivalent. Preserve working code and explain deviations.

```text
rescuebite-ai/
├── AGENTS.md
├── RESCUEBITE_AI_MASTER_RND.md
├── README.md
├── .gitignore
├── frontend/
│   ├── app/
│   │   ├── (public)/
│   │   ├── (auth)/
│   │   └── (dashboard)/
│   ├── components/
│   ├── features/
│   ├── hooks/
│   ├── lib/
│   ├── types/
│   └── public/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   ├── api/v1/routes/
│   │   └── tests/
│   ├── alembic/
│   ├── alembic.ini
│   ├── pyproject.toml
│   └── .env.example
└── docs/
    ├── architecture.md
    ├── api-contracts.md
    ├── database-erd.md
    ├── ux-flows.md
    └── testing-plan.md
```

---

# PART F — FINAL DEFINITION OF DONE

RescueBite AI is not “complete” just because pages render. The MVP is considered demonstrable only when:

- all four roles can sign in and are restricted appropriately;
- donor can publish a structured surplus listing;
- an approved NGO can discover and request it;
- partial allocation is transactionally safe;
- a verified volunteer can be assigned and confirm pickup/drop-off;
- expiry and listing states are enforced server-side;
- critical actions produce audit events;
- notifications work or show a clear configured/unconfigured state;
- Groq assistance is optional, validated, rate-limited, and never a safety authority;
- the system has meaningful tests and setup/deployment instructions;
- user research and operational limitations are documented honestly;
- no fake partnerships, safety approvals, user counts, or impact figures are shown.

**The guiding principle:** Build trust, traceability, and reliable coordination first. Add AI only where it measurably reduces user effort or improves decision support.
