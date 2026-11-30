(function (BP) {
  "use strict";

  const root = document.getElementById("dig-sections");
  const segNav = document.getElementById("dig-segments");
  const msgEl = document.getElementById("dig-msg");
  let loaded = false;
  let digBlurbSniffQuery = "";
  let activeDigSectionId = "";
  let digAiNeedsKey = false;

  function setMsg(text, kind) {
    if (!msgEl) return;
    if (!text) {
      msgEl.textContent = "";
      msgEl.className = "bp-msg muted hidden";
      return;
    }
    msgEl.textContent = text;
    msgEl.className = "bp-msg " + (kind || "muted");
    msgEl.classList.remove("hidden");
  }

  function warningCopy(code) {
    if (code === "catalog_empty") {
      return "Tag a few books in Kennel — Dig picks taste from your catalogued bones.";
    }
    if (code === "openlibrary_unavailable") {
      return "Open Library did not respond — along-the-trail picks may be empty.";
    }
    if (code === "ai_unavailable") {
      return "AI scout could not run this time — try again in a bit.";
    }
    if (code.startsWith("ai_error:")) {
      return code.slice("ai_error:".length);
    }
    if (code === "ai_more_cap") {
      return "AI scout list is full for now (24 picks cap).";
    }
    if (code === "ai_more_empty") {
      return "No new AI picks that round — try again later.";
    }
    return "";
  }

  const digAiSetup = () => document.getElementById("dig-ai-key-setup");
  const digAiKeyInput = () => document.getElementById("dig-ai-api-key");
  const digAiModelInput = () => document.getElementById("dig-ai-api-model");
  const digAiKeyMsg = () => document.getElementById("dig-ai-key-msg");

  function setDigAiKeyMsg(text, kind) {
    const el = digAiKeyMsg();
    if (!el) return;
    if (!text) {
      el.textContent = "";
      el.className = "bp-msg muted hidden";
      return;
    }
    el.textContent = text;
    el.className = "bp-msg " + (kind || "muted");
    el.classList.remove("hidden");
  }

  function toggleDigAiSetup(show) {
    const card = digAiSetup();
    if (!card) return;
    card.classList.toggle("hidden", !show);
    card.hidden = !show;
  }

  async function hydrateDigAiKeyForm() {
    const keyEl = digAiKeyInput();
    const modelEl = digAiModelInput();
    if (!keyEl) return;
    try {
      const data = await BP.api("/api/study/settings");
      const def = data?.default_openai_model || data?.effective_model || "";
      const vendor = data?.api_vendor === "xai" ? "xAI" : data?.api_vendor ? "OpenAI" : "";
      if (modelEl) {
        modelEl.placeholder = def ? (vendor ? `${def} (${vendor} default)` : def) : "optional override";
        modelEl.value = data?.openai_model || "";
      }
      if (data?.openai_configured && data?.openai_key_hint) {
        keyEl.placeholder = `Key saved (${data.openai_key_hint}) — paste to replace`;
      }
    } catch {
      /* optional */
    }
  }

  async function saveDigAiKey() {
    const key = digAiKeyInput()?.value.trim() || "";
    if (!key) {
      setDigAiKeyMsg("Paste an API key first.", "err");
      return;
    }
    setDigAiKeyMsg("Saving…", "muted");
    try {
      const body = { provider: "openai", openai_api_key: key };
      const model = digAiModelInput()?.value.trim();
      if (model) body.openai_model = model;
      await BP.api("/api/study/settings", { method: "POST", body });
      if (digAiKeyInput()) digAiKeyInput().value = "";
      setDigAiKeyMsg("Saved on your account. Loading AI scout…", "info");
      toggleDigAiSetup(false);
      await loadDigPicks();
    } catch (err) {
      setDigAiKeyMsg(err.message || "Could not save key", "err");
    }
  }

  const blurbModal = () => document.getElementById("dig-blurb-modal");
  const blurbTitle = () => document.getElementById("dig-blurb-modal-title");
  const blurbAuthors = () => document.getElementById("dig-blurb-modal-authors");
  const blurbText = () => document.getElementById("dig-blurb-modal-text");

  function closeDigBlurbModal() {
    blurbModal()?.classList.add("hidden");
    digBlurbSniffQuery = "";
  }

  function openDigBlurbModal(item) {
    const modal = blurbModal();
    const titleEl = blurbTitle();
    const authorsEl = blurbAuthors();
    const textEl = blurbText();
    if (!modal || !titleEl || !textEl) return;
    const title = String(item.title || "").trim() || "Pick";
    const authors = String(item.authors || "").trim();
    const desc = String(item.description || "").trim();
    titleEl.textContent = title;
    if (authorsEl) {
      authorsEl.textContent = authors;
      authorsEl.classList.toggle("hidden", !authors);
    }
    textEl.textContent = desc || "No description yet.";
    digBlurbSniffQuery = item.sniff_query || item.title || "";
    modal.classList.remove("hidden");
    document.getElementById("dig-blurb-modal-close")?.focus();
  }

  function renderRow(item) {
    const card = document.createElement("article");
    card.className = "bp-card bp-dig-card";
    const title = BP.escapeHtml(item.title || "");
    const authors = item.authors ? "<p class=\"muted bp-dig-card__authors\">" + BP.escapeHtml(item.authors) + "</p>" : "";
    const reason = item.reason
      ? "<p class=\"bp-dig-card__reason muted\">" + BP.escapeHtml(item.reason) + "</p>"
      : "";
    const badge = item.in_kennel
      ? '<span class="bp-dig-badge">In kennel</span>'
      : "";
    const cover = item.cover_url
      ? '<img class="bp-dig-card__cover" src="' +
        BP.escapeHtml(item.cover_url) +
        '" alt="" loading="lazy" decoding="async" />'
      : "";
    const descRaw = String(item.description || "").trim();
    const blurbBlock = descRaw
      ? '<p class="bp-dig-card__blurb muted" data-collapsed="1">' + BP.escapeHtml(descRaw) + "</p>"
      : "";
    const q = item.sniff_query || item.title || "";
    card.innerHTML =
      '<div class="bp-dig-card__row">' +
      cover +
      '<div class="bp-dig-card__main">' +
      "<h3 class=\"bp-dig-card__title\">" +
      title +
      "</h3>" +
      authors +
      blurbBlock +
      reason +
      "</div></div>" +
      '<div class="bp-dig-card__foot">' +
      badge +
      '<button type="button" class="bp-btn bp-dig-sniff">Sniff this</button>' +
      "</div>";
    if (descRaw) {
      const more = document.createElement("button");
      more.type = "button";
      more.className = "bp-dig-card__blurb-more";
      more.textContent = "More";
      more.setAttribute("aria-haspopup", "dialog");
      more.addEventListener("click", () => openDigBlurbModal(item));
      const main = card.querySelector(".bp-dig-card__main");
      if (main) main.appendChild(more);
    }
    card.querySelector(".bp-dig-sniff")?.addEventListener("click", () => {
      BP.sniffWithQuery?.(q);
    });
    return card;
  }

  function pickDefaultSectionId(sections) {
    const withItems = sections.find((s) => (s.items || []).length);
    return (withItems || sections[0])?.id || "";
  }

  function setActiveDigSection(id) {
    if (!id || id === activeDigSectionId) return;
    activeDigSectionId = id;
  }

  function applyDigSectionVisibility() {
    if (!root) return;
    root.querySelectorAll(".bp-dig-section").forEach((el) => {
      const on = el.dataset.digSection === activeDigSectionId;
      el.classList.toggle("bp-dig-section--active", on);
      el.hidden = !on;
    });
    segNav?.querySelectorAll(".bp-dig-seg").forEach((btn) => {
      const on = btn.dataset.digSection === activeDigSectionId;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-selected", on ? "true" : "false");
    });
    if (digAiNeedsKey) {
      toggleDigAiSetup(activeDigSectionId === "ai");
      if (activeDigSectionId === "ai") void hydrateDigAiKeyForm();
    } else {
      toggleDigAiSetup(false);
    }
  }

  function renderDigSegments(sections) {
    if (!segNav) return;
    segNav.innerHTML = "";
    sections.forEach((section) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "bp-dig-seg";
      btn.dataset.digSection = section.id || "";
      btn.setAttribute("role", "tab");
      const count = (section.items || []).length;
      const label = section.title || "Picks";
      btn.textContent = count ? label + " (" + count + ")" : label;
      btn.setAttribute("aria-selected", "false");
      btn.addEventListener("click", () => {
        setActiveDigSection(section.id || "");
        applyDigSectionVisibility();
      });
      segNav.appendChild(btn);
    });
    segNav.classList.remove("hidden");
    segNav.hidden = sections.length < 2;
  }

  function appendAiMoreButton(wrap, section) {
    if (section.id !== "ai" || !section.more_available || section.needs_key) return;
    wrap.querySelector(".bp-dig-ai-more-row")?.remove();
    const foot = document.createElement("p");
    foot.className = "bp-dig-ai-more-row";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "bp-btn bp-dig-ai-more";
    btn.textContent = "More recommendations";
    btn.addEventListener("click", () => void loadDigAiMore(btn));
    foot.appendChild(btn);
    wrap.appendChild(foot);
  }

  function syncAiSegmentCount(count) {
    segNav?.querySelectorAll(".bp-dig-seg").forEach((btn) => {
      if (btn.dataset.digSection !== "ai") return;
      const label = "AI scout (optional)";
      btn.textContent = count ? label + " (" + count + ")" : label;
    });
  }

  function patchAiSection(section) {
    const wrap = root?.querySelector('[data-dig-section="ai"]');
    if (!wrap) return;
    const introMd = String(section.intro_md || "").trim();
    let introEl = wrap.querySelector(".bp-dig-section__intro");
    if (introMd) {
      if (!introEl) {
        introEl = document.createElement("div");
        introEl.className = "bp-dig-section__intro bp-prose";
        wrap.insertBefore(introEl, wrap.firstChild?.nextSibling || null);
      }
      if (typeof BP.formatChangelog === "function") {
        introEl.innerHTML = BP.formatChangelog(introMd);
      } else {
        introEl.textContent = introMd;
      }
    }
    wrap.querySelectorAll(":scope > p.muted").forEach((el) => el.remove());
    let list = wrap.querySelector(".bp-dig-list");
    const items = section.items || [];
    if (!items.length) {
      if (list) list.remove();
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = "Nothing here yet.";
      wrap.insertBefore(empty, wrap.querySelector(".bp-dig-ai-more-row"));
    } else {
      if (!list) {
        list = document.createElement("div");
        list.className = "bp-dig-list";
        const moreRow = wrap.querySelector(".bp-dig-ai-more-row");
        wrap.insertBefore(list, moreRow || null);
      }
      list.innerHTML = "";
      items.forEach((item) => list.appendChild(renderRow(item)));
    }
    appendAiMoreButton(wrap, section);
    syncAiSegmentCount(items.length);
  }

  async function loadDigAiMore(btn) {
    const prev = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Fetching…";
    setMsg("", "");
    let data;
    try {
      data = await BP.api("/api/dig-picks/ai-more", {
        method: "POST",
        body: "{}",
        signal: AbortSignal.timeout(60000),
      });
      const section = {
        id: "ai",
        title: "AI scout (optional)",
        items: data.items || [],
        intro_md: data.intro_md || "",
        needs_key: false,
        more_available: !!data.more_available,
      };
      patchAiSection(section);
      const warnLines = (data.warnings || []).map(warningCopy).filter(Boolean);
      const added = data.added | 0;
      if (added > 0) {
        setMsg("Added " + added + " pick" + (added === 1 ? "" : "s") + ".", "info");
      } else if (warnLines.length) {
        setMsg(warnLines.join(" "), "info");
      }
    } catch (err) {
      setMsg(err.message || "Could not fetch more picks", "err");
      btn.disabled = false;
      btn.textContent = prev;
      return;
    }
    btn.disabled = false;
    btn.textContent = prev;
    const wrap = root?.querySelector('[data-dig-section="ai"]');
    if (!data?.more_available) {
      wrap?.querySelector(".bp-dig-ai-more-row")?.remove();
    }
  }

  function renderSection(section) {
    const wrap = document.createElement("section");
    wrap.className = "bp-dig-section" + (section.id ? " bp-dig-section--" + section.id : "");
    wrap.dataset.digSection = section.id || "";
    wrap.hidden = true;
    const h = document.createElement("h2");
    h.className = "bp-dig-section__title visually-hidden";
    h.textContent = section.title || "";
    wrap.appendChild(h);
    const introMd = String(section.intro_md || "").trim();
    if (introMd) {
      const intro = document.createElement("div");
      intro.className = "bp-dig-section__intro bp-prose";
      if (typeof BP.formatChangelog === "function") {
        intro.innerHTML = BP.formatChangelog(introMd);
      } else {
        intro.textContent = introMd;
      }
      wrap.appendChild(intro);
    }
    const items = section.items || [];
    if (section.id === "ai" && section.needs_key) {
      const hint = document.createElement("p");
      hint.className = "muted";
      hint.textContent =
        "The first three Dig sources need no API key. Add a key above only if you want optional AI scout picks.";
      wrap.appendChild(hint);
    } else if (!items.length) {
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = "Nothing here yet.";
      wrap.appendChild(empty);
    } else {
      const list = document.createElement("div");
      list.className = "bp-dig-list";
      items.forEach((item) => list.appendChild(renderRow(item)));
      wrap.appendChild(list);
    }
    appendAiMoreButton(wrap, section);
    if (section.id === "bestsellers" && section.meta) {
      const foot = document.createElement("p");
      foot.className = "muted bp-dig-foot";
      const parts = [];
      if (section.meta.updated) parts.push("List updated " + section.meta.updated);
      if (section.meta.attribution) parts.push(section.meta.attribution);
      foot.textContent = parts.join(" — ");
      wrap.appendChild(foot);
    }
    return wrap;
  }

  async function loadDigPicks() {
    if (!root) return;
    if (!loaded) {
      root.innerHTML = '<p class="muted">Digging up ideas…</p>';
      if (segNav) {
        segNav.innerHTML = "";
        segNav.hidden = true;
        segNav.classList.add("hidden");
      }
    }
      setMsg("", "");
    try {
      const data = await BP.api("/api/dig-picks", { signal: AbortSignal.timeout(60000) });
      loaded = true;
      const sections = data.sections || [];
      digAiNeedsKey = sections.some((s) => s.id === "ai" && s.needs_key);
      root.innerHTML = "";
      sections.forEach((sec) => root.appendChild(renderSection(sec)));
      renderDigSegments(sections);
      activeDigSectionId = pickDefaultSectionId(sections);
      applyDigSectionVisibility();
      const warnLines = (data.warnings || []).map(warningCopy).filter(Boolean);
      if (warnLines.length) setMsg(warnLines.join(" "), "info");
    } catch (err) {
      root.innerHTML = "";
      setMsg(err.message || "Could not load Dig picks", "err");
    }
  }

  document.getElementById("dig-blurb-modal-close")?.addEventListener("click", closeDigBlurbModal);
  document.getElementById("dig-blurb-modal")?.addEventListener("click", (ev) => {
    if (ev.target === ev.currentTarget) closeDigBlurbModal();
  });
  document.getElementById("dig-blurb-modal-sniff")?.addEventListener("click", () => {
    const q = digBlurbSniffQuery;
    closeDigBlurbModal();
    if (q) BP.sniffWithQuery?.(q);
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key !== "Escape") return;
    const modal = blurbModal();
    if (modal && !modal.classList.contains("hidden")) closeDigBlurbModal();
  });

  document.getElementById("dig-ai-key-save")?.addEventListener("click", () => void saveDigAiKey());

  BP.loadDigPicks = loadDigPicks;
  BP.closeDigBlurbModal = closeDigBlurbModal;
})(window.BookPup);