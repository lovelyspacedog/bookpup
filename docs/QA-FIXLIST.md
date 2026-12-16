# BookPup QA fix list (2026-12-15 manual run)

Source: manual QA on https://bookpup.tonypup.box.ca (`bookpup-test-status3.txt`).

**Legend:** `[x]` shipped · `[ ]` verify on prod · `[!]` still open

---

## P0 — Product bugs

| ID | Status | Notes |
| --- | --- | --- |
| READ-4 | [x] | 1.8.45 — cancel bookmark prompt |
| NAV-6 | [x] | 1.8.45 — About outside app shell |
| GUIDE-3 | [ ] | 1.8.48 — `reused_catalogued` + auto-advance tag when practice MOBI already catalogued (Moby Dick). **Retest** after 1.8.48 |
| SNIFF-5 | [x] | 1.8.46 retest PASS |
| ADM-13 | [x] | 1.8.46 retest PASS |
| INT-1 | [x] | 1.8.46 retest PASS |
| FC-5 / CAT-6 | [x] | 1.8.46 retest PASS |
| SNIFF-9 | [ ] | 1.8.48 — 4MB `read_json` on **`POST /api/search/saved`** (was draft-only in 1.8.47). **Retest** 1000-row bookmark |
| PACK-4 / PACK-6 | [x] | 1.8.45 (invite/reactions); PACK-4 active badge after reload noted in 1.8.44 only |

## P1 — Correctness / UX

| ID | Status | Notes |
| --- | --- | --- |
| FC-3 | [!] | Persuasion **Published 1789** from OL pick — `publish_year` fix did not help this title |
| SNIFF-1 | [!] | Whitespace-only sniff still runs (partial) |
| GUIDE-5, SNIFF-13, FC-4, READ-5 | [ ] | **AI** — llama-server down → HTTP 404 HTML / API 502. Ops: `ensure_server` on deploy + `start`; **retest when health/maintenance clears and sample model responds** |

## Operations (Expedition)

- [x] Deploy no longer kills `llama-server` (1.8.46)
- [x] Background `ensure_server` when `ai_enabled` (deploy-remote + `start`)
- [ ] Confirm `GET /api/study/settings` → `guide_ask_ready: true` after deploy (manual SSH if llama exited again)

## Quick retest (live **1.8.48**)

1. **GUIDE-3** — `testuser` with existing **Moby Dick.mobi**: Walk the Trail → fetch step should reuse catalogued book, skip Fresh catches, advance **Tag** → complete → logout/login → **Walk the Trail again**.
2. **SNIFF-9** — 1000-row pride search → Bookmark → one `POST /api/search/saved` → 200.
3. **AI** — Ask the guide, Sharpen, Suggest tags, Study summarize with **Server sample model** (all 200, no 404 HTML).

## Test data on `testuser` (from last retest)

Persuasion + Moby Dick.mobi catalogued; Ginny Stevens untagged in Fresh catches; bookmark **QA persuasion C**; Walk the Trail **not finished**.