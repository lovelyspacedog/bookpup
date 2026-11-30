(function (BP) {
  "use strict";

  let copilotReady = false;

  async function refreshCopilotReady() {
    if (!BP.state?.authHeader) {
      copilotReady = false;
      syncCopilotButtons();
      return false;
    }
    try {
      const data = await BP.api("/api/study/settings");
      copilotReady = !!data?.copilot_ready;
    } catch {
      copilotReady = false;
    }
    syncCopilotButtons();
    return copilotReady;
  }

  function syncCopilotButtons() {
    document.querySelectorAll("[data-bp-copilot]").forEach((el) => {
      el.classList.toggle("hidden", !copilotReady);
      el.disabled = !copilotReady;
    });
  }

  function applyTagSuggestion(suggestion, applyFn) {
    if (!suggestion || typeof applyFn !== "function") return;
    const fields = [
      "title",
      "authors",
      "tags",
      "series",
      "series_index",
      "isbn",
      "publisher",
      "pubdate",
      "comments",
    ];
    const patch = {};
    fields.forEach((key) => {
      const v = suggestion[key];
      if (v !== undefined && v !== null && String(v).trim() !== "") {
        patch[key] = v;
      }
    });
    applyFn(patch, suggestion);
  }

  function renderQuerySuggestions(data) {
    const box = document.getElementById("search-query-copilot-out");
    if (!box) return;
    box.innerHTML = "";
    const tip = document.createElement("p");
    tip.className = "bp-msg muted";
    tip.textContent = data.tip || "";
    box.appendChild(tip);
    const list = document.createElement("div");
    list.className = "bp-copilot-query-list";
    (data.queries || []).forEach((row) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "bp-btn secondary bp-copilot-query-pick";
      btn.textContent = row.query;
      btn.title = row.why || row.query;
      btn.addEventListener("click", () => {
        const q = document.getElementById("query");
        if (q) q.value = row.query;
        box.classList.add("hidden");
      });
      list.appendChild(btn);
    });
    box.appendChild(list);
    box.classList.remove("hidden");
  }

  async function sharpenSniffQuery() {
    const intentEl = document.getElementById("query");
    const intent = (intentEl?.value || "").trim();
    const msg = document.getElementById("search-msg");
    const channel = document.getElementById("channel")?.value;
    if (!intent) {
      if (msg) {
        msg.textContent = "Type what you are looking for, then tap Sharpen query.";
        msg.className = "bp-msg muted";
      }
      return;
    }
    const btn = document.getElementById("search-query-copilot-btn");
    if (btn) {
      btn.disabled = true;
      btn.setAttribute("aria-busy", "true");
    }
    if (msg) {
      msg.textContent = "Sharpening query…";
      msg.className = "bp-msg muted";
    }
    try {
      const data = await BP.api("/api/search/query-suggest", {
        method: "POST",
        body: { intent, irc_target: channel },
      });
      renderQuerySuggestions(data);
      if (msg) {
        msg.textContent = "Pick a query below or edit the box, then sniff.";
        msg.className = "bp-msg muted";
      }
    } catch (err) {
      if (msg) {
        msg.textContent = err.message || "Query helper failed";
        msg.className = "bp-msg err";
      }
    } finally {
      if (btn) {
        btn.disabled = !copilotReady;
        btn.removeAttribute("aria-busy");
      }
    }
  }

  function closeExplainModal() {
    const modal = document.getElementById("copilot-explain-modal");
    if (modal) modal.classList.add("hidden");
    document.body.classList.remove("bp-reader-open");
  }

  async function explainJob(jobId) {
    if (!jobId || !copilotReady) return;
    const modal = document.getElementById("copilot-explain-modal");
    const summaryEl = document.getElementById("copilot-explain-summary");
    const detailEl = document.getElementById("copilot-explain-detail");
    const stepsEl = document.getElementById("copilot-explain-steps");
    const msgEl = document.getElementById("copilot-explain-msg");
    if (!modal || !summaryEl || !stepsEl) return;
    summaryEl.textContent = "";
    if (detailEl) detailEl.textContent = "";
    stepsEl.innerHTML = "";
    if (msgEl) {
      msgEl.textContent = "Thinking…";
      msgEl.className = "bp-msg muted";
      msgEl.classList.remove("hidden");
    }
    modal.classList.remove("hidden");
    document.body.classList.add("bp-reader-open");
    try {
      const data = await BP.api(
        "/api/jobs/" + encodeURIComponent(String(jobId)) + "/explain-failure",
        { method: "POST", body: {} }
      );
      summaryEl.textContent = data.summary || "";
      if (detailEl) detailEl.textContent = data.what_happened || "";
      stepsEl.innerHTML = "";
      (data.next_steps || []).forEach((step) => {
        const li = document.createElement("li");
        li.textContent = step;
        stepsEl.appendChild(li);
      });
      if (msgEl) msgEl.classList.add("hidden");
    } catch (err) {
      if (msgEl) {
        msgEl.textContent = err.message || "Could not explain this failure";
        msgEl.className = "bp-msg err";
        msgEl.classList.remove("hidden");
      }
    }
  }

  function mountSearchErrorHelp(job) {
    if (!copilotReady || !job?.id) return;
    const wrap = document.getElementById("search-fetch-explain-wrap");
    if (!wrap) {
      const host = document.getElementById("search-msg");
      if (!host?.parentNode) return;
      const el = document.createElement("p");
      el.id = "search-fetch-explain-wrap";
      el.className = "bp-search-explain-wrap hidden";
      host.parentNode.insertBefore(el, host.nextSibling);
    }
    const box = document.getElementById("search-fetch-explain-wrap");
    if (!box) return;
    box.innerHTML = "";
    box.classList.remove("hidden");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "bp-link-btn";
    btn.textContent = "Explain this failure (AI)";
    btn.addEventListener("click", () => void explainJob(job.id));
    box.appendChild(btn);
  }

  function clearSearchErrorHelp() {
    const box = document.getElementById("search-fetch-explain-wrap");
    if (box) {
      box.classList.add("hidden");
      box.innerHTML = "";
    }
  }

  document.getElementById("search-query-copilot-btn")?.addEventListener("click", () => void sharpenSniffQuery());
  document.getElementById("copilot-explain-close")?.addEventListener("click", closeExplainModal);

  BP.copilot = {
    get ready() {
      return copilotReady;
    },
    refresh: refreshCopilotReady,
    applyTagSuggestion,
    explainJob,
    mountSearchErrorHelp,
    clearSearchErrorHelp,
  };

})(window.BookPup);