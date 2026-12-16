# BookPup QA fix list (2026-12-15 manual run)

Source: manual QA on https://bookpup.tonypup.box.ca v1.8.44 (`bookpup-test-status.txt`).

**Legend:** `[x]` done · `[ ]` todo / verify

---

## P0 — Product bugs (v1.8.45)

- [x] **READ-4** — Cancel bookmark label prompt must not save
- [x] **NAV-6** — About dialog visible from login screen
- [x] **GUIDE-3** — Walk the Trail completion per-user + persist POST
- [x] **SNIFF-5** — Disable **Enable Bark** on Every ebook net
- [x] **ADM-13** — Reset admin shell on login as non-admin
- [x] **INT-1** — OPDS `charset=utf-8`
- [x] **FC-5 / CAT-6** — Kennel list refresh after tag/edit
- [x] **SNIFF-9** — Large workspace draft limit + UI error
- [x] **PACK-4 / PACK-6** — Invite + reactions without reload

## P1 — Correctness / UX

- [x] **FC-3** — Open Library `publish_year` when present
- [x] **Walk Trail** — Skip toss when practice book catalogued
- [x] **SNIFF-1** — Empty sniff validation
- [x] **NAV-3** — Close **More** menu on desktop viewport
- [x] **Menus** — Library **More** menu flips above anchor (v1.8.46)
- [x] **GUIDE-6** — `guide_ask_ready` only when llama/Ollama/key actually up (v1.8.46)

## P0 — Operations (Expedition)

- [x] **AI** — Stop killing llama on deploy; background `ensure_server` when `ai_enabled` (v1.8.46). Llama woken on Expedition 2026-12-16.
- [x] **502** — IRC feed poll exponential backoff (v1.8.46)

## Re-test checklist (live v1.8.46)

- [ ] NAV-6, GUIDE-3 (login + Pack digest), SNIFF-5, READ-4, FC-5/CAT-6, SNIFF-9 (1000 rows), INT-1, ADM-13
- [ ] GUIDE-5, SNIFF-13, FC-4, READ-5 with sample model after deploy