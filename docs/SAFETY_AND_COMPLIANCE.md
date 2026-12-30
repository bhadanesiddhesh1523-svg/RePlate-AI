# SAFETY_AND_COMPLIANCE.md — RescueBite AI

Last updated: 2026-12-21 · This document is a product-requirements aid, **not legal advice**. Real operation needs review by qualified food-safety and legal professionals and partner SOPs.

## 1. Posture
RescueBite AI is a coordination tool. It does not inspect, certify, or guarantee food. The donor is responsible for truthful declarations; the platform enforces declared deadlines and records accountability. AI image understanding is not food inspection and cannot identify pathogens, temperature history, freshness, or allergen absence.

## 2. Non-negotiable rules
1. Treat applicable FSSAI requirements (including the Recovery and Distribution of Surplus Food Regulations, 2019) as product requirements pending legal and food-safety review.
2. The platform must not enable distribution after the declared or applicable deadline.
3. For prepared meals capture: name, source, preparation date/time, last date/time for consumption, and veg/non-veg declaration as applicable.
4. For packaged food, preserve original label details; never obscure them in images or records.
5. Require storage, transport, and handover declarations; exact requirements are confirmed against current official guidance and partner SOPs.
6. Provide "Report a safety concern" on listings, allocations, and deliveries.
7. Never present AI output as a safety clearance. Never write "AI-verified", "fresh", or "safe" in the UI.
8. Reveal exact pickup address only to approved users with an accepted request or assignment.

## 3. Donor declaration (draft text — needs legal review before use)
> I confirm that the information I have entered about this food is accurate to the best of my knowledge, including its source, preparation time, and the last time it should be consumed. I confirm it has been stored and handled hygienically. I understand RescueBite AI does not inspect or certify food and that I remain responsible for my declarations.

Record `declaration_accepted_at`, the declaring user, and the declaration version.

## 4. Incident workflow
1. Any participant reports a concern (categories: suspected spoilage · incorrect declaration · allergen issue · packaging/label issue · temperature/storage issue · no-show or pickup failure · suspicious organization · other).
2. The listing moves to `INCIDENT_REVIEW`; new requests and allocations are blocked; affected parties are notified.
3. Admin triages: gather facts, contact parties, decide the outcome (resume, cancel, close, suspend an organization).
4. Outcome and notes are recorded and audited.
5. If anyone reports illness: tell them to seek medical care and contact the appropriate local health authority; preserve records; escalate for legal review.

## 5. Privacy and data protection
- Minimize personal data; send the model no phone numbers, private documents, or precise addresses.
- Public discovery uses coarse (~1 km) location; exact location is role- and acceptance-gated.
- Record consent (terms, privacy, location, donor declaration) with version and timestamp.
- Provide a privacy notice, retention policy, and an account-deletion request pathway. Retention periods: **to be decided with legal review**.
- Check applicability of India's Digital Personal Data Protection Act, 2023 with qualified counsel before real users.
- Logs exclude secrets, tokens, full addresses, and documents.

## 6. Pilot gate (all required before real operation)
- [ ] Partner organizations have agreed to participate (named, in writing).
- [ ] Legal/FSSAI and food-safety review of workflows and declarations completed.
- [ ] Partner SOPs for storage, transport, and handover agreed.
- [ ] Terms of use, privacy notice, and retention policy published.
- [ ] Incident response contact and process staffed.
- [ ] Organizations and volunteers verified by an admin.
- [ ] Demo data removed from the production database.

## 7. Official references (re-check before use)
FSSAI Recovery and Distribution of Surplus Food Regulations, 2019 (Gazette PDF) · FSSAI IFSA "Save Food, Share Food, Share Joy" · FoodCloud (workflow example, not a feature to claim as novel). Full links are in `docs/research/RND_REPORT.md` §26.
