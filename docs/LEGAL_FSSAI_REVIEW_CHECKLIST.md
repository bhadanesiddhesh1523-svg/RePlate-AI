# FSSAI & Legal Human Review Checklist — RescueBite AI

> **STATUS: NOT COMPLETE — HUMAN QUALIFIED REVIEW REQUIRED.**  
> This checklist is a product-readiness aid, **not legal advice**. RescueBite AI must **not** operate with real surplus food or real users until qualified Indian food-safety and legal professionals complete, date, and sign off on every applicable item below.

Reviewer Name: `____________________________`  
Role / Credentials: `________________________`  
Review Date: `______________________________`  
Pilot Geography (assumed): `Nashik, Maharashtra, India`

---

## 1. FSSAI Recovery & Distribution of Surplus Food Regulations, 2019
- [ ] Re-verify the current official FSSAI Recovery and Distribution of Surplus Food Regulations, 2019 (and any amendments/advisories issued after 2019).
- [ ] Confirm mandatory **prepared meal** listing fields: dish name, food source/establishment, date & time of preparation, last date/time for consumption, veg/non-veg declaration, allergen declaration.
- [ ] Confirm mandatory **packaged food** fields: preserve original label details, batch/expiry/best-before visibility, FSSAI licence number where applicable.
- [ ] Confirm whether FSSAI licence/registration numbers must be collected and verified during Donor and NGO onboarding before approving organizations.
- [ ] Review server-enforced buffers (`PREP_BUFFER_MINUTES`, `TRANSIT_BUFFER_MINUTES`, `RESERVATION_TTL_MINUTES`) against food-safety guidance for hot-held, chilled, and ambient surplus foods.
- [ ] Confirm maximum safe-holding duration rules (if any) per food category and whether different categories require distinct buffer/handling fields.

## 2. Donor Handling Declaration & Accountability Wording
- [ ] Review and approve the final donor declaration wording shown before listing publish (see `docs/SAFETY_AND_COMPLIANCE.md` §3 draft text).
- [ ] Confirm the English (`en`), Hindi (`hi`), and Marathi (`mr`) translations preserve the exact legal meaning.
- [ ] Confirm declaration version tracking (`declaration_accepted_at`, `declared_by`, declaration version) satisfies audit/evidentiary needs.
- [ ] Confirm platform disclaimers clearly state that RescueBite AI **does not inspect, certify, or guarantee food safety**, and that AI assistance (text or image) is advisory only.

## 3. Storage, Transport, Handover & Cold-Chain SOPs
- [ ] Approve partner SOPs for containers, temperature maintenance during transit, hygiene, and allergen separation.
- [ ] Review pickup and drop-off handover verification rules (6-digit OTP / QR code, single-use, 15-min expiry, 5-attempt lockout, actor logging).
- [ ] Define conditions under which a volunteer or NGO must **refuse** food at pickup/drop-off (e.g., broken seal, odour, temperature abuse, missed deadline).
- [ ] Confirm documentation retained when a delivery fails, is cancelled, or an incident is filed.

## 4. Incident Response & Illness Escalation
- [ ] Confirm designated 24/7 or pilot-hours incident response contact and SLA.
- [ ] Review incident categories (`suspected_spoilage`, `incorrect_declaration`, `allergen_issue`, `packaging_label_issue`, `temperature_storage_issue`, `no_show_pickup_failure`, `suspicious_organization`, `quantity_anomaly`, `other`).
- [ ] Verify the response playbook for suspected **foodborne illness** (advise seeking medical care, notify local health authority/FSSAI Food Safety Officer, preserve audit/listing records, legal escalation).
- [ ] Confirm criteria for suspending a Donor, NGO, or Volunteer organization pending investigation.

## 5. Privacy, Consent & Data Protection (DPDP Act, 2023)
- [ ] Assess applicability of India's **Digital Personal Data Protection Act, 2023** (and current rules/commencement status) with qualified counsel.
- [ ] Approve **Terms of Use**, **Privacy Notice**, and **Consent** text (`terms`, `privacy`, `location`, `donor_declaration`) in `en`, `hi`, and `mr`.
- [ ] Approve **data retention periods** for:
  - User accounts & `deletion_requested` fulfillment SLA (`POST /api/v1/me/deletion-request`)
  - Organization verification documents (and deletion/masking after review)
  - Handover OTP/QR hashes, refresh tokens, idempotency keys
  - Append-only `audit_logs` and food-safety incident records (legal hold vs anonymization)
- [ ] Confirm data minimization rules for Groq AI prompts (no phone numbers, exact addresses, verification docs, tokens, or raw DB rows).
- [ ] Confirm whether coarse `~1 km` public coordinate rounding (`ADR-0008`) adequately protects donor privacy before request acceptance.

## 6. Pilot Agreements & Operational Readiness
- [ ] Written consent / MOUs signed with named pilot **donor** and **NGO** partner organizations (remove any unverified claims).
- [ ] Volunteer vetting criteria, background/ID expectations, and safety/liability terms approved.
- [ ] Verify **all DEMO / synthetic test rows** are removed from the production database before pilot launch.
- [ ] Confirm grievance officer contact details published in the footer/privacy notice.

## 7. Sign-Off
| Area | Reviewer | Decision (`Approved` / `Changes Required`) | Date |
|---|---|---|---|
| Food safety / FSSAI | `________________` | `________________` | `________` |
| Legal / liability & terms | `________________` | `________________` | `________` |
| Privacy / DPDP Act | `________________` | `________________` | `________` |
| Partner SOPs | `________________` | `________________` | `________` |
