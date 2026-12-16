# BookPup changelog

## 1.8.48

- **Fix — Walk the Trail:** when the practice MOBI is already catalogued (same tutorial file as Moby Dick), the tour marks tag done and advances instead of stalling on Fresh catches.
- **Fix — Sniff:** large bookmarks accept the same 4 MB JSON body limit as workspace drafts on `POST /api/search/saved`.

## 1.8.47

- **Fix — Walk the Trail:** if the practice fetch finishes before the **Fetch your row** coach step, the tour advances instead of stalling on a **Done** row.
- **Fix — Sniff:** bookmarking sends open results in one request (no separate draft sync required for large lists).
- **Fix — Ops:** `start` brings up **llama-server** when `ai_enabled` (sample Study / Ask the guide).

## 1.8.46

- **Fix — Ops:** deploy no longer kills **llama-server**; restarts sample AI in the background when `ai_enabled`.
- **Fix — AI:** `guide_ask_ready` / sample model require a live llama process (not just files on disk).
- **Fix — Kennel:** **More** action menu flips above the button when near the bottom of the screen.
- **Fix — IRC:** feed polling backs off on errors (fewer 502 storms).

## 1.8.45

- **Fix — QA:** Login **About** dialog; per-user **Walk the Trail** completion synced to server; **Enable Bark** off on Every ebook net; admin UI clears on non-admin login; Kennel refreshes after tag/edit; large sniff bookmarks; OPDS UTF-8 title; reader bookmark cancel; pack reactions/invites update in place; Open Library publish year prefers edition years.

## 1.8.44

- **Dig:** Refresh **Popular on the trail** bundled list (`updated` 2026-12-09, NYT Combined Print & E-Book Fiction week of 13 Dec 2026).

## 1.8.43

- **Kennel — Tag:** optional **Suggest tags (AI)** on Fresh catches (same API key / Ollama / server sample as Study).
- **Sniff:** optional **Sharpen query** turns plain-language intent into IRC-friendly keywords for your sniff source.
- **Fetch queue:** **Explain** on failed sniff/fetch jobs — plain-language summary and next steps from the job log.

## 1.8.42

- **Fix — API:** `BP.api` JSON-stringifies object bodies (fixes **Ask the guide** `Expecting value…` parse error).
- **Pup guide — Ask:** no API key → household **Ollama** (`ollama_enabled`, `ollama_base_url`, `ollama_model`) or server sample **llama** when ready; cloud key still preferred.

## 1.8.41

- **UX — Maintenance:** rapid deploys show a **dismissible banner** only — BookPup stays fully usable (no full-page lockout).

## 1.8.40

- **Pup guide:** pages aligned with sniff sources, API keys, and maintenance; **Ask the guide** (OpenAI/xAI key on **Your tag**) answers from the walkthrough text.
- **UX:** Pup guide AI panel hidden until a per-account API key is saved.

## 1.8.39

- **Fix — Dig:** **More recommendations** no longer fails with a JSON parse error (POST body was sent as `[object Object]`).

## 1.8.38

- **UX — Your tag / Pack roster:** save, replace, or remove your **Study** and **Dig AI scout** API key under **Your tag**; admins set keys per pup with **AI key** on **Pack roster**.

## 1.8.37

- **UX — Maintenance mode:** when **3 or more commits** ship within **30 minutes**, the site shows a maintenance notice (frequent restarts / sign-outs until updates settle). Clears automatically once the window quiets down.

## 1.8.36

- **Reader — Study:** optional **Send entire ebook** — concatenates the book (capped via `ai_max_whole_book_chars`, default 100k) for summarize and ask; section mode unchanged. Cloud API keys can send more than the server sample.

## 1.8.35

- **Dig — AI scout:** **More recommendations** fetches another batch (up to 24 total), skips titles you already saw, and updates the list in place.

## 1.8.34

- **UX — copy:** **Study** and **Dig → AI scout** framed as optional add-ons — core Dig and normal reading need no API key.

## 1.8.33

- **Dig — AI scout:** fourth pill when you save an **OpenAI or xAI API key on your account** (same per-pup key as Reader Study); taste-aware picks with a formatted intro. Key form lives on the **AI scout** section — each household pup manages their own key.

## 1.8.32

- **Fix — Study:** clears a saved **gpt-…** model when your key is **xAI** (was hitting xAI with OpenAI model names → “Request failed”). Model field stays blank unless you override; placeholder shows the real default (**grok-4.20-0309-non-reasoning**).

## 1.8.31

- **Reader — Study:** xAI default model **grok-4.20-0309-non-reasoning** (cheapest current tier on xAI; no reasoning-token overhead for summaries). OpenAI default stays **gpt-4o-mini**.

## 1.8.30

- **Reader — Study:** accepts **xAI** keys (`xai-…`) and routes them to the xAI API; OpenAI keys unchanged.

## 1.8.29

- **Reader — Study:** **OpenAI API key** per pup (recommended) — paste in Study; server keeps the small **llama sample** as optional “try it” mode with a clear weak-model disclaimer.

## 1.8.28

- **UX — Dig:** Three cramped columns replaced with **source pills** and one full-width pick list; cards use a tighter cover + **Sniff this** footer row.

## 1.8.27

- **Fix — Reader:** Device↔epub % anchor locks only after resume settles (stops locking at ~0% and jumping to ~53% on Next).

## 1.8.26

- **Fix — Reader:** Converted MOBI progress bar maps **e-reader %** across paging (Kindle ~7% vs epub.js ~53% at the same place — no jump on Next).

## 1.8.25

- **Fix — Reader:** Converted MOBI/AZW keeps **e-reader %** on the progress bar after resume (no jump when epub.js spine % differs). Stale **BookPup web** reading is reset from linked device kosync on open.

## 1.8.24

- **Fix — Kennel/KOReader:** Kennel **Read** no longer overwrites the **linked device fingerprint** on kosync (~77% web clobbering ~7% Kindle). Web progress is stored under the Kennel file hash instead.

## 1.8.23

- **Kennel:** KOReader sync picker no longer shows bare **Unknown title** — uses % and device until KOReader **Send document metadata** supplies real titles; links remember names for next time.

## 1.8.22

- **Reader:** Kennel **Read** asks before overwriting **kosync** when e-reader progress changed since you opened the book (KOReader stays source of truth unless you confirm).

## 1.8.21

- **Kennel:** KOReader sync picker shows **book titles** (device metadata, catalog links, or linked fingerprints). Kosync now stores optional **metadata** from KOReader when **Send document metadata** is enabled.

## 1.8.20

- **Kennel:** **KOReader sync** modal lists **recent e-reader progress already on the server** — pick a row instead of guessing MD5s when Kennel and device files differ (LocalSend upload optional).

## 1.8.19

- **Fix — Kennel/KOReader:** Linked device fingerprints no longer fall back to Kennel's own partial MD5 (avoids 0% **BookPup web** wiping resume). Clear stale in-reader CFI when a link has no server progress yet; modal warns when the upload fingerprint has nothing on kosync.

## 1.8.18

- **Kennel:** KOReader sync link modal shows **step-by-step status**, surfaces errors, and uploads device files in **chunks with a progress bar** (large MOBI-friendly).

## 1.8.17

- **Kennel:** Catalogued book **More** menu (Read + compact overflow) with **KOReader sync…** — paste device partial MD5 or upload the e-reader file to link progress.

## 1.8.16

- **Fix — Kennel/KOReader:** Stop Kennel **Read** from writing 0% over device sync; **GET /reading** merges kosync for converted books; reader warns when no e-reader fingerprint is linked (re-download from OPDS).

## 1.8.15

- **Fix — Kennel/KOReader:** MOBI and other converted formats resume by **synced %** (not KOReader CFI on the derived EPUB). Kennel reader no longer overwrites e-reader kosync with 0% at open.

## 1.8.14

- **Sniff/Fetch:** Queued and running downloads count toward each pup's kennel quota (staging bytes plus a declared reserve from offer size, or 64 MB when unknown); import sessions still reserve as before.

## 1.8.13

- **Kennel/KOReader:** **Read** resumes EPUB/MOBI from wireless sync (% or KOReader CFI); saving position in the browser updates kosync for your e-reader without replacing your in-Kennel CFI scroll state.

## 1.8.12

- **Fix — OPDS/KOReader:** acquisition feeds now emit real Atom `rel` / `href` link attributes (KOReader no longer shows “Cannot get catalog info from nil” when opening a book).

## 1.8.11

- **Dig:** **More** on a pick opens the full description in a dialog instead of expanding the card.

## 1.8.10

- **Dig:** **Popular on the trail** ships blurbs in bundled `dig-bestsellers.json` (15/15 on current list) and fills gaps when Expedition uses `dig-bestsellers-live.json`.
- **Dig:** Operator script `scripts/enrich_dig_bestsellers.py` refreshes bundled descriptions offline.

## 1.8.9

- **Fix:** **Dig** loads reliably — `/api/dig-picks` no longer blocks on live cover/blurb fetches; Open Library author picks use shorter search timeouts. Dig shows an error if the request exceeds 45 seconds instead of spinning forever.

## 1.8.8

- **Fix:** **Dig** tab no longer hangs on **Digging up ideas…** — popular-list blurbs use server cache only on each load; along-the-trail blurb fetches are capped when the Open Library pick list is first built.

## 1.8.7

- **Dig:** **Along the trail** and **Popular on the trail** show book descriptions (Google Books / Open Library, cached on the server). Tap **More** on a card to read the full blurb.
- **Dig:** Custom `dig_bestsellers_url` JSON feeds may include optional `description` on each item.

## 1.8.6

- **Dig:** Refresh **Popular on the trail** bundled list (`updated` 2026-11-29, NYT Combined Print & E-Book Fiction week of 30 Nov 2025).

## 1.8.5

- **Sniff:** **Notify rules** on bookmarks — optional **AND** / **OR** across scheduled bookmarks before **BookPup** Pack messages; works with **scheduled sniff digest** (`POST /api/search/schedule-combine`).

## 1.8.4

- **Sniff:** **Scheduled sniff digest** — one **BookPup** private message per tick when several bookmark watches find new rows (set `sniff_schedule_digest: false` in `config.json` for one message per bookmark).

## 1.8.3

- **Fix — Walk the Trail:** **Catalogued bones** coach step no longer thrashes scroll on iPhone (spotlight targets your practice card; no repeat scroll nudges).

## 1.8.2

- **Fix — Kennel:** Admin tabs no longer auto-save another pup's finished fetch into your **Fresh catches**; queue backfill and **Tag** save stay scoped to the job owner.

## 1.8.1

- **Fix — Den chatter:** **Enable Bark** no longer deadlocks the IRC worker (sniffs could stick on **Waking IRC link…** after a bark).

## 1.8.0

- **UX:** **What's new** — **1.7.x** patch notes rolled into an abridged history block (same style as **1.6** / **1.7.0**).

## 1.7 — dig & kennel polish

Patch lines **1.7.0**–**1.7.32** (history only — live patch is current `VERSION` on **What's new** and `GET /api/health`).

- **Dig:** New **Dig** tab — catalog picks, Open Library suggestions, **Popular on the trail** (bundled + optional live `dig_bestsellers_url`); **Sniff this** on each row; jacket art from your kennel or Open Library cache.
- **Kennel:** **Flow** cover carousel for **Catalogued bones**; two-row catalog toolbar; centered tag/cover/account dialogs with live cover preview; **In progress** filter, **Last read** sort, **Surprise me**, deep links, duplicate-title warning; grid covers use full jackets.
- **Sniff / Fetch:** **Every ebook net** and **Undernet** reliability fixes; cross-network fetch fallback before fail; **Fetch fail inbox** for admins; longer Soulseek poll and honest **in progress** status; **Sniff again** for last query.
- **Fix — Trust:** Chunked upload quota sessions; proxy-aware login throttle; generic 500 bodies; Walk the Trail tag focus and practice-toss cleanup.
- **UX:** Hound-head tab favicon; sign-in brand stack; **Pup guide** and **What's new** in one overflow tab.

## 1.6

Patch lines **1.6.0**–**1.6.8** (history only — live patch is current `VERSION` on **What's new** and `GET /api/health`).

- **Pack:** **Pack chat v2** — attach **catalogued books** (recommend or offer copy) and **kennel invites**; reply quotes; **paw / heart / laugh** reactions; owner invites accept lend/give from the chat card; tighter compose row, pending attachment chip, compact reaction pills and footer **Reply** / **Remove**.
- **Kennel:** Chunked **Upload file** over ~3 MB (proxy-safe); quota usage includes `derived/` cache; empty **shelf** filter copy; toss modal hooks for automation and no longer toggles reader layout.
- **Reader:** MOBI→EPUB derived cache **v2**/**v3** — strip justify/letter-spacing, collapse spaced NCX titles; Study **Copy study notes** tries `execCommand` when the Clipboard API is blocked.
- **Fix — Sniff/Fetch:** Zero-match searches clear open results; DCC rejects offers above 512 MB (or remaining kennel space) with 32 MB zip cap on search; re-fetch avoids `File exists`; cancelled downloads drop partial **Fresh catches** and staged files.
- **Fix — Pack/KOReader/Security:** Claim-copy reserves attachment under lock; `POST /users/create` accepts household `accounts.json` pups; disabled accounts revoke bearer sessions; sideload `HEAD` no longer leaks metadata; login rate-limit persists in `login_throttle.json` across restart; README API table matches auth.
- **Ops/Docs:** `HEAD` **200** on manifest, service worker, and sideload links; `GET /api/search/saved`; `GET /api/ready` ensures IRC worker thread; README **Manual QA & browser automation**.

## 1.5 — community operator

Patch lines **1.5.0**–**1.5.4** (history only — live patch is current `VERSION` on **What's new** and `GET /api/health`).

- **Operator:** **docs/DEPLOY.md** for any VPS; SSH-key deploy via `scripts/deploy-remote.sh`; Whatbox keeps `./deploy.sh`; no default `public_url` on new installs; `GET /api/health` reports `public_url_configured`; example `packaging/config.example.json`, production smoke `scripts/smoke_production.py`, hosting-neutral About/Pup guide copy.
- **UX:** **About** dialog and **Pup guide** readable Inter typography; guide markdown tables (e.g. Page 2 loop) render instead of raw pipe text.
- **Kennel:** **Shelves** — create named shelves, filter **Catalogued bones**, **Manage shelf…** to assign catalogued books.

## 1.4 — take your kennel beyond the browser

Patch lines **1.4.0**–**1.4.18** (history only — live patch is current `VERSION` on **What's new** and `GET /api/health`).

- **UX:** Install BookPup on your phone (**Add to Home Screen**, **Neon Kennel** icon); offline **Pup guide** / **What's new**; **Keep offline** for catalogued **EPUB**/**PDF**; sign-in/header logos; header **version** opens **About**, **logo** refreshes to **Sniff**; pre-**1.3** release notes abridged in **What's new**.
- **Kennel:** **Send to e-reader…** — one-time HTTPS link; **Email to my Kindle** when household SMTP is set (`kindle_smtp` on health); fresh `smtp_*` without restart.
- **Pack:** **Walk the Trail** onboard tour (practice sniff → fetch → tag → **Pack chat**); **Pack digest** lists pups who have not finished; completion syncs across devices.
- **Reader:** Mobile polish; keyboard shortcuts and comic dual-page zoom/pan; **Copy study notes** with reading position; Study resume per section.
- **Ops:** **Health** vs **readiness** (`GET /api/ready`); sample **systemd**, **nginx**, **PKGBUILD** under `packaging/`; CI/E2E smoke docs.

## 1.3

Patch lines **1.3.0**–**1.3.110** (history only — live patch is current `VERSION` on **What's new** and `GET /api/health`).

- **Walk the Trail:** **New here?** onboard + step-by-step coach (practice sniff, Den chatter, tutorial MOBI **Fetch**, tag, queue, **Pack chat** with **BugBot** / **FeatureCat**); shipped tutorial fixture; mobile coach dock/scroll/spotlight/tap fixes; optional cleanup; confetti on complete; restart from **Pup guide** page 1 (**Walk the Trail again** lives there, not **Sniff**).
- **Pack:** household **Pack chat** (everyone + PMs, online presence, unread sidebar badges, compact **Remove**); **BugBot** bug DMs + **Feature inbox**; **FeatureCat** requests + **Feature inbox**; instant bot intros and **clear** to reset a bot thread.
- **Kennel & sniff:** whole-kennel **Sharing** (**lend** read/download or **give** copies) + **Browsing** picker; **Scheduled sniff** on the sniff card and bookmarks (collapsed summary, owner **BookPup** PM on new rows); **Fetch queue** opens on **All**; mobile kennel toolbar rows; **Fresh catch** done alert no longer replays after tag/toss or sign-out.
- **UX & copy:** lay-friendly **Pup guide**; labels aligned (**Fresh catches**, **Catalogued bones**, **Study**, **Scheduled sniff**); mobile **Sniff source** short labels; **Head out** under **More** on small screens; header weather (later removed in **1.3.66**).
- **Reader:** CBZ/CBR one-finger pan on mobile, including at 100% zoom.
- **Sniff — schedules & bookmarks (early 1.3):** bookmark **Schedule sniff** + server tick; compact **Open results & bookmarks** row; optional `sniff_schedule_*` config.
- **Security:** staging downloads scoped to job owner; `..` blocked in staging ids; library quota includes covers; SSRF guards on cover-from-URL and optional `ntfy_server`; atomic JSON for accounts, catalog, and reading state; safer zip extract; login field no longer prefilled from server.
- **UI:** readable native select menus; **About BookPup** from the header/logo; sniff toolbar sticks above the table, compact fetch buttons, bookmarks below results; **Den chatter** hidden until IRC activity; empty sniff card shows **Open results & bookmarks** only; cover/tag lookups show spinners; **What to sniff for** superbar (recent queries, **Clear** outside the field).
- **Sniff:** **Sniff source** labels and hints; default **Main trail · IRCHighway #ebooks**; **IRCHighway #bookz** removed; paginated filtered results with type badges; **Wipe matches** respects active filters; live queue/connect status; reliable sniff/fetch polling and queue backfill; **EPUB only** auto-off when it would hide every row; Undernet catalogue titles (no bare IDs).
- **Sniff — XDCC index:** [xdccsearch.com](https://xdccsearch.com) metasearch channel (warez yard, separate from IRC **All networks**); inline `POST /api/search` results; Den logs for index searches.
- **Sniff — Soulseek:** **Peer trail · Soulseek (slskd)** on Expedition; inline sniff; auto-reconnect when slskd is disconnected; per-user and household caps (`soulseek_limits` on accounts); health reports `soulseek.server_logged_in` / `server_state`.
- **Fetch:** XDCC index DCC to pack bots; **bot preflight** and two-phase DCC wait (`download_offer_timeout`, `bot_status_stale_seconds`); fast fail on **!get** refusals, **0 matches**, and stale bots; **Project Gutenberg** HTTPS fallback (EPUB first) with Den **Project Gutenberg fallback:** lines; Soulseek transfer completion and on-disk path fixes.
- **Kennel:** finished downloads land in **Fresh catches** (no **Got a bone!**); **Stash in kennel** confirms before **Tag this book**; ghost row cleanup after account wipe; list filter **Clear**; uploads/stash/import match expanded **Read** formats.
- **Reader (early 1.3):** MOBI/AZW paginated dual-page; CBZ/CBR pan/zoom/dual-page (per-page on CBZ); **FB2, DJVU, LIT, CHM, RTF, CB7**, sandboxed **Markdown/HTML** via Calibre; comic **Debug…** on archive errors.
- **Den / queue:** feed owner fix so IRC lines show; sniff/download backfill when the browser misses polls; clearer notes when filters hide all rows.
- **Config / health:** `xdcc_search_enabled`, `xdcc_search_url`, `BOOKPUP_XDCC_MOCK`; optional fetch timeouts in `~/.config/bookpup/config.json`.

## Through 1.2.x

Patch lines **0.x**–**1.2.9** (history only — live patch is current `VERSION` on **What's new** and `GET /api/health`).

- **1.2 — Mobile, sniff, and kennel polish:** fixed bottom tab bar + **More** menu; **Fetch selected** and finish toasts; **Recent** query UX; stricter **In kennel** matching; **IRCHighway #ebooks** recommended default; admin **Pack digest** + household backup zip; catalog **Export** JSON; **Queue best picks** batch fetch; **Copy study notes**; tab **a11y**; **Group by** / **Sort by** replaces old **Series**-only view.
- **1.1 — Household catalog extras:** row **In kennel** hints, EPUB-only / hide foreign bots / best-pick highlight; **Series** view with gap hints; duplicate stash fingerprint; **Upload file** on Fresh catches; **OPDS** `/opds/catalog`; desktop notifications + optional download **ntfy**; CBZ in **Reader**; friendlier queue copy.
- **1.0 — Stable household GA:** multi-user IRC search/fetch, library, KOReader sync, Calibre import, and in-browser reader ship as production-ready (Reader Study and IRC reliability stay optional). Sessions survive restart; `GET /api/health` + deploy checks; `public_url`; per-account **Den chatter**; MOBI/EPUB position saved on close; CI smoke tests and v1.0 ops docs.
- **0.9 — Networks, workspace, and pup voice:** **IRCHighway**, **Undernet**, **Rizon** channels and **All networks** merged search; Undernet bot rewrite and connect fixes; named **Open results** drafts/bookmarks with **Save** / **Load** / reorder; **Den chatter** **Bark** (opt-in) and **Post**; **Send to pup**; pup-play UI phrasing; 12-page **Pup guide** + **What's new** tab; login backdrop and mobile layout polish.
- **0.8 — Multi-user household:** per-account libraries, quotas, and covers; admin **Accounts** (create, quota, remove); **Pass to pup** / **Send to…** between accounts; account password changes; IRC live feed filters.
- **0.7 — Queue visibility and Reader Study:** per-job IRC **Status** column, faster queue poll, toasts; search history + autocomplete; optional on-VPS **Study** via `llama-server` + `install_reader_ai.sh` (summarize + Q&A on EPUB/TXT).
- **0.6 — KOReader:** wireless **Progress sync** at your BookPup URL; **Import KOReader** sidecar zip / `.lua` on registered books (partial MD5 match, chunked import). Full Kindle/USB steps live in the **Pup guide**.
- **0.5 — Register and covers:** **Staged** vs **Registered** library; metadata editor + **Search Online**; DuckDuckGo (and optional Google) cover search; manual cover upload; authenticated library **Download**.
- **0.4 — Reader and library foundations:** chunked **Import Calibre**; grid/list library; fuzzy filter; mobile-friendly layout; EPUB dual-page; server-side last position and bookmarks; idle IRC disconnect; this **What's new** page in the nav.
- **0.3 — Auth and queue:** bearer login; **Fetch queue** tab; job **Dismiss**; Calibre `part-*.calibre-data` import; safer IRC reconnect timing.
- **Earlier prototypes:** IRC `@search` + DCC download, staging, 10 GB library cap, MOBI/AZW reader via kindleunpack.