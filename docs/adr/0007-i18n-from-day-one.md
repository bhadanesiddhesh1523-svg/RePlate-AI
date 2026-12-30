# ADR-0007: UI internationalization from Phase 1

- **Status:** Accepted
- **Date:** 2026-12-21

## Context
Marathi, Hindi, and English support is part of the product hypothesis. Retrofitting i18n after layouts and copy are built is costly, and Devanagari needs different font and spacing handling.

## Decision
Use next-intl with en/hi/mr message files from Phase 1. Design every component for longer strings and Devanagari line height. Hindi and Marathi copy is reviewed by a native speaker before release.

## Consequences
Slightly more work per feature, far less rework later. Requires a translation review step and a language switch in the shell.
