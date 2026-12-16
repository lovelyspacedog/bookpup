# BookPup — manual browser QA checklist

Use **https://bookpup.tonypup.box.ca** or local dev (`BOOKPUP_IRC_MOCK=1 BOOKPUP_XDCC_MOCK=1 python3 bookpup.py` → http://127.0.0.1:18478). Mock mode exercises UI/API, not live IRC/XDCC/Soulseek.

**Test accounts:** `testuser` / `testuser`, `testadmin` / `testadmin`

---

## Preconditions

- [ ] P-1 — `GET /api/health` → `ok: true`, `config_dir_writable: true`, version matches **About**
- [ ] P-2 — Note which **Sniff source** entries exist (tests vary by server config)
- [ ] P-3 — Fresh browser profile (or private window) per role when testing auth isolation
- [ ] P-4 — Second browser/device for Pack chat, sharing, concurrent reading
- [ ] P-5 — Optional: API key on one account for AI tests; KOReader/Kindle for sync tests

---

## 1. Login, session, logout

- [ ] AUTH-1 — Open `/` → login screen (title, fields, **Come inside**)
- [ ] AUTH-2 — Wrong password for `testuser` → error, stay on login
- [ ] AUTH-3 — `testuser` / `testuser` → app shell, **Sniff** active, **Head out** visible
- [ ] AUTH-4 — Refresh → still signed in
- [ ] AUTH-5 — **Head out** (header or **More → Head out**) → login; APIs require auth again
- [ ] AUTH-6 — `testadmin` / `testadmin` → **Your tag** shows admin (Pack roster, inboxes)
- [ ] AUTH-7 — As `testuser`, `GET /api/admin/digest` → 403

---

## 2. Shell, navigation, About

- [ ] NAV-1 — Tabs: Sniff, Dig, Kennel, Fetch queue, Pack → correct panels
- [ ] NAV-2 — **More → Your tag**, **Pup guide** → overflow tabs work
- [ ] NAV-3 — Mobile/narrow width → bottom tabs + **More**; controls usable
- [ ] NAV-4 — Header version button → **About** dialog
- [ ] NAV-5 — Header logo → refresh lands on **Sniff**
- [ ] NAV-6 — Login **About** (title button) → About from login screen
- [ ] NAV-7 — **What's new** from About → changelog renders
- [ ] NAV-8 — IRC pill + queue status on Sniff → update after sniff/fetch

---

## 3. Pup guide & Walk the Trail

- [ ] GUIDE-1 — **Previous** / **Next** → one page per heading
- [ ] GUIDE-2 — Page 1 → **Walk the Trail** → coach on Sniff
- [ ] GUIDE-3 — Complete tour → completion; **Walk the Trail again** label
- [ ] GUIDE-4 — Repeat tour → no mobile scroll thrash on Fresh catches step
- [ ] GUIDE-5 — **Ask the guide** (if AI available) → answers from walkthrough only
- [ ] GUIDE-6 — No key/Ollama/sample → **Ask the guide** hidden or unavailable

---

## 4. Sniff (search)

- [ ] SNIFF-1 — Empty submit → validation, no crash
- [ ] SNIFF-2 — Search on default/Main trail → results table
- [ ] SNIFF-3 — **Filter results** (e.g. EPUB) → visible rows only; none deleted
- [ ] SNIFF-4 — Change **Sniff source**, search again → sensible behavior
- [ ] SNIFF-5 — **Every ebook net** (if listed) → Bark disabled while selected
- [ ] SNIFF-6 — Recent-query autocomplete → pick runs search
- [ ] SNIFF-7 — **Sniff again** → last query on *current* source
- [ ] SNIFF-8 — **Open results** → last finished sniff restores
- [ ] SNIFF-9 — **Bookmark** → Load / Remove / ↑↓; ~25 cap messaging
- [ ] SNIFF-10 — New sniff finishes → replaces open results (bookmark preserves old)
- [ ] SNIFF-11 — **Fetch** one row → queue + completion notice
- [ ] SNIFF-12 — **Fetch selected** / **Queue highlighted picks** → batch limits
- [ ] SNIFF-13 — **Sharpen query** (if AI) → pick suggestion → sniff
- [ ] SNIFF-14 — **Scheduled sniff** → saves; (time) BookPup DM/digest in Pack chat
- [ ] SNIFF-15 — **Notify rules** AND vs OR → matches copy when schedules fire
- [ ] SNIFF-16 — Quota hints on `testuser` (if caps enabled)

---

## 5. Dig (recommendations)

- [ ] DIG-1 — **Dig** tab → source pills
- [ ] DIG-2 — **From your kennel** → picks or empty state
- [ ] DIG-3 — **Along the trail** → picks; **More** dialog
- [ ] DIG-4 — **Popular on the trail** → list; **Sniff this**
- [ ] DIG-5 — **Sniff this** → Sniff + query
- [ ] DIG-6 — **In kennel** badge when catalog match exists
- [ ] DIG-7 — **AI scout** (with key) → intro + picks; pill counts
- [ ] DIG-8 — **More recommendations** → new batch, no dupes, ~24 max
- [ ] DIG-9 — Without key → AI pill hidden/prompt; other pills OK

---

## 6. Kennel — Fresh catches

- [ ] FC-1 — After fetch → item in **Fresh catches**; badge if used
- [ ] FC-2 — **Tag** dialog → title, author, tags, **More details**, cover
- [ ] FC-3 — **Search Online** → metadata without breaking save
- [ ] FC-4 — **Suggest tags (AI)** (if available)
- [ ] FC-5 — Save → **Catalogued bones**; removed from Fresh catches
- [ ] FC-6 — **Toss** → confirm → removed
- [ ] FC-7 — Sniff checklist **Fresh catches** step updates

---

## 7. Kennel — Catalogued bones

- [ ] CAT-1 — Grid / List / **Flow** → Flow only when **Group by → None**
- [ ] CAT-2 — **Group by** → correct grouping
- [ ] CAT-3 — **Sort by** / **Last read** → order updates
- [ ] CAT-4 — Filter **In progress**
- [ ] CAT-5 — Cover progress pills (~%)
- [ ] CAT-6 — **Edit tags** → saves
- [ ] CAT-7 — **Toss** → random phrase confirm
- [ ] CAT-8 — **Surprise me** → opens **Read**
- [ ] CAT-9 — **Copy link** → highlights book; `?owner=` on shared shelves
- [ ] CAT-10 — **Read** → reader opens
- [ ] CAT-11 — **Send to e-reader…** → original/EPUB; link/email per config
- [ ] CAT-12 — **Keep offline** (EPUB/PDF) + **On this device** filter
- [ ] CAT-13 — **Remove offline copy**
- [ ] CAT-14 — **Pass to pup…**
- [ ] CAT-15 — **Export** JSON (if in UI)

---

## 8. Kennel — Shelves

- [ ] SH-1 — **New shelf…**
- [ ] SH-2 — Filter by shelf
- [ ] SH-3 — **Manage shelf…** → multi-shelf membership
- [ ] SH-4 — Toss book → off all shelves

---

## 9. Kennel — Sharing

- [ ] SHARE-1 — Request lend/give (`testadmin` ↔ `testuser`)
- [ ] SHARE-2 — Approve **Lend** vs **Give** → correct capabilities
- [ ] SHARE-3 — **Browsing** → own vs shared kennel
- [ ] SHARE-4 — Pack chat BookPup note on access request

---

## 10. Kennel — Import

- [ ] IMP-1 — **Import Calibre**
- [ ] IMP-2 — **Import KOReader**
- [ ] IMP-3 — Near-quota import on `testuser` → clear quota error

---

## 11. Fetch queue

- [ ] Q-1 — States: queued → running → done/failed
- [ ] Q-2 — **Cancel**
- [ ] Q-3 — **Dismiss** on failed/finished errors
- [ ] Q-4 — Back-to-back fetches → one at a time
- [ ] Q-5 — **Explain** on failed job (if AI)
- [ ] Q-6 — Tab badge updates

---

## 12. Den chatter

- [ ] DEN-1 — Sniff/fetch → panel + log lines
- [ ] DEN-2 — **Hide other pups**
- [ ] DEN-3 — **Copy** log
- [ ] DEN-4 — **Drop link** when idle
- [ ] DEN-5 — **Enable Bark** (non–all-networks source)

---

## 13. Reader

- [ ] READ-1 — EPUB navigate; position persists
- [ ] READ-2 — MOBI/AZW (if in library)
- [ ] READ-3 — CBZ **Dual page**, active page, zoom/pan
- [ ] READ-4 — In-book bookmarks
- [ ] READ-5 — **Study**: Summarize / Ask (section)
- [ ] READ-6 — **Send entire ebook** in Study
- [ ] READ-7 — **Copy study notes** includes location
- [ ] READ-8 — Reopen Study same section → notes restored
- [ ] READ-9 — Kosync conflict prompt while reader open
- [ ] READ-10 — Resume after KOReader link → sensible %
- [ ] READ-11 — **Escape** closes Study before exit

---

## 14. Pack chat

- [ ] PACK-1 — Household channel → second pup sees message
- [ ] PACK-2 — Private message between accounts
- [ ] PACK-3 — **Attach…** catalogued book (recommend vs copy)
- [ ] PACK-4 — Kennel invite card → accept lend/give
- [ ] PACK-5 — **Reply** threading
- [ ] PACK-6 — Reactions: paw, heart, laugh
- [ ] PACK-7 — **BugBot** / **FeatureCat**; `clear` in thread
- [ ] PACK-8 — Green online dot
- [ ] PACK-9 — BookPup bot DMs (scheduled sniff)

---

## 15. Your tag (`testuser`)

- [ ] TAG-1 — Display name → Pack chat
- [ ] TAG-2 — Password change with wrong current → rejected
- [ ] TAG-3 — Password change with correct → re-login (revert after test if needed)
- [ ] TAG-4 — Save/replace/remove **Study & AI scout** API key
- [ ] TAG-5 — Kindle / OPDS copy on **Your tag**
- [ ] TAG-6 — PWA **Install BookPup** (if offered)
- [ ] TAG-7 — No Pack roster / admin inboxes

---

## 16. Admin — Pack roster (`testadmin`)

- [ ] ADM-1 — **Pack roster** lists users; no passwords shown
- [ ] ADM-2 — **Add pup** (temp) → login → remove after test
- [ ] ADM-3 — **Set login** / password reset
- [ ] ADM-4 — **Quota** on `testuser` → limit messaging
- [ ] ADM-5 — **AI key** on roster for another pup
- [ ] ADM-6 — **Wipe** pup kennel → account remains
- [ ] ADM-7 — **Remove** temp pup
- [ ] ADM-8 — Danger zone **Wipe a pup's kennel** → admin password
- [ ] ADM-9 — **Bug inbox** / **Feature inbox**
- [ ] ADM-10 — **Fetch fail inbox** + markdown detail
- [ ] ADM-11 — **Pack digest** (Walk the Trail incomplete)
- [ ] ADM-12 — **Download household backup** → non-empty ZIP
- [ ] ADM-13 — `testuser` cannot see/use admin UI or APIs

---

## 17. Maintenance & resilience

- [ ] MNT-1 — Maintenance banner (if active) → dismissible; app usable
- [ ] MNT-2 — Dismiss banner → stays dismissed for session
- [ ] MNT-3 — Server restart → signed out; re-login
- [ ] MNT-4 — Slow network (DevTools throttle) → no duplicate submits

---

## 18. PWA & offline

- [ ] PWA-1 — Install; launch from home screen
- [ ] PWA-2 — Offline → login shell, **Pup guide**, **What's new**
- [ ] PWA-3 — Offline + **Keep offline** book → **Read** works
- [ ] PWA-4 — Offline Sniff/fetch/Pack chat → needs-server behavior
- [ ] PWA-5 — Back online → sync reading position

---

## 19. Integrations (device or curl)

- [ ] INT-1 — OPDS client → catalogued bones only
- [ ] INT-2 — KOReader Progress sync → picker rows on **KOReader sync…**
- [ ] INT-3 — Link sync row to catalog book → **Read** resumes at %
- [ ] INT-4 — One-time sideload link → ~1h expiry
- [ ] INT-5 — **Email to my Kindle** (if Gmail configured)

---

## 20. Cross-browser & a11y spot checks

- [ ] A11Y-1 — Keyboard: login, tabs, dialogs
- [ ] A11Y-2 — Tablist screen reader spot-check
- [ ] A11Y-3 — Firefox + Chromium → sniff → fetch → tag → read
- [ ] A11Y-4 — iOS Safari / Android Chrome → tabs, Walk the Trail, Flow

---

## 21. Security & isolation

- [ ] SEC-1 — `testuser` cannot access other users' library APIs
- [ ] SEC-2 — Lend shelf → cannot alter owner metadata inappropriately
- [ ] SEC-3 — XSS-like strings in chat/tags → escaped in UI
- [ ] SEC-4 — After logout → session invalid for `/api/*`

---

## Suggested passes

- [ ] **Smoke (~30 min):** P-1, AUTH 1–6, NAV 1–5, SNIFF-2+11, FC-2+5, CAT-10, Q-1, PACK-1, TAG-1, ADM-13
- [ ] **Household (~60 min):** Sharing + Pack attach + Pass to pup + two browsers
- [ ] **Power user:** Bookmarks, schedule, shelves, Flow, offline, KOReader/OPDS
- [ ] **Admin:** Section 16 on `testadmin`
- [ ] **AI optional:** Dig AI, Sharpen, Suggest tags, Explain, Ask the guide, Study — skip if no key/Ollama/sample

---

## Test data hygiene

- [ ] Toss or wipe disposable fetch/tag test books when done
- [ ] Reset `testuser` password if TAG-3 changed it
- [ ] Remove temp pups from ADM-2
- [ ] Walk the Trail practice book → tour cleanup or admin wipe if needed