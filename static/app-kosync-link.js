(function () {
  "use strict";

  const modal = document.getElementById("lib-kosync-modal");
  const closeBtn = document.getElementById("lib-kosync-close");
  const kennelMd5 = document.getElementById("lib-kosync-kennel-md5");
  const linkedMd5 = document.getElementById("lib-kosync-linked-md5");
  const md5Input = document.getElementById("lib-kosync-md5");
  const fileInput = document.getElementById("lib-kosync-file");
  const statusEl = document.getElementById("lib-kosync-status");
  const stepsEl = document.getElementById("lib-kosync-steps");
  const progressBox = document.getElementById("lib-kosync-progress");
  const progressFill = document.getElementById("lib-kosync-progress-fill");
  const progressLabel = document.getElementById("lib-kosync-progress-label");
  const applyBtn = document.getElementById("lib-kosync-apply");
  const titleEl = document.getElementById("lib-kosync-title");
  const candidatesBox = document.getElementById("lib-kosync-candidates");
  const candidateList = document.getElementById("lib-kosync-candidate-list");

  const CSRF = { "X-Bookpup": "1" };
  const MD5_STEPS = [
    { id: "validate", label: "Validate fingerprint" },
    { id: "link", label: "Link device file to catalog" },
    { id: "kosync", label: "Load KOReader progress" },
    { id: "apply", label: "Apply reading position" },
  ];
  const FILE_STEPS = [
    { id: "prepare", label: "Prepare upload" },
    { id: "upload", label: "Upload device file" },
    { id: "fingerprint", label: "Compute fingerprint" },
    { id: "link", label: "Link & apply progress" },
  ];

  let activeItem = null;
  let activeStepId = null;

  function authHeaders() {
    const h = window.BookPup?.state?.authHeader;
    return { ...CSRF, ...(h ? { Authorization: h } : {}) };
  }

  function clearProgressUi() {
    progressBox?.classList.add("hidden");
    if (progressFill) progressFill.style.width = "0%";
    if (progressLabel) progressLabel.textContent = "0%";
  }

  function resetStepsUi() {
    stepsEl?.classList.add("hidden");
    if (stepsEl) stepsEl.innerHTML = "";
    activeStepId = null;
    clearProgressUi();
  }

  function formatSyncWhen(ts) {
    if (!ts) return "";
    const ms = Number(ts) > 1e12 ? Number(ts) : Number(ts) * 1000;
    try {
      return new Date(ms).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
    } catch {
      return "";
    }
  }

  function renderCandidates(payload) {
    if (!candidateList || !candidatesBox) return;
    const rows = payload?.candidates || [];
    const hintEl = candidatesBox.querySelector(".bp-kosync-candidates-hint");
    candidateList.innerHTML = "";
    if (!rows.length) {
      candidatesBox.classList.add("hidden");
      return;
    }
    candidatesBox.classList.remove("hidden");
    if (hintEl && payload.missing_device_titles > 0) {
      hintEl.textContent =
        "No book titles on these rows yet — in KOReader turn on Progress sync → Send document metadata, open each book, and sync once. Until then, match by % and time below.";
    }
    for (const row of rows) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "bp-kosync-candidate" + (row.linked_item_id && row.linked_item_id !== activeItem?.id ? " mapped" : "");
      btn.setAttribute("role", "option");
      const pct = Math.round(Number(row.percentage || 0) * 1000) / 10;
      const titleLine = document.createElement("span");
      titleLine.className = "bp-kosync-candidate-title";
      const pctEarly = Math.round(Number(row.percentage || 0) * 1000) / 10;
      const displayTitle =
        row.display_title ||
        row.title ||
        row.user_label ||
        row.hint_title ||
        (row.linked_item_id && row.linked_item_id !== activeItem?.id ? row.linked_title : null) ||
        `${pctEarly}% on ${row.device || "e-reader"}`;
      titleLine.textContent = displayTitle;
      if (row.title_from_device === false && !row.user_label && !row.hint_title) {
        titleLine.classList.add("muted");
      }
      btn.appendChild(titleLine);
      const meta = document.createElement("span");
      meta.className = "bp-kosync-candidate-meta";
      const when = formatSyncWhen(row.timestamp);
      const bits = [`${pct}%`, row.device || "e-reader"];
      if (row.authors) bits.push(String(row.authors));
      else if (row.filename) bits.push(String(row.filename));
      if (when) bits.push(when);
      meta.textContent = bits.join(" · ");
      btn.appendChild(meta);
      const tail = document.createElement("span");
      tail.className = "bp-kosync-candidate-tail muted";
      if (row.linked_title && row.linked_item_id && row.linked_item_id !== activeItem?.id) {
        tail.textContent = `Linked to ${row.linked_title}`;
      } else if (!row.linked_item_id) {
        tail.textContent = `not linked · ${String(row.document || "").slice(0, 8)}…`;
      } else {
        tail.textContent = String(row.document || "").slice(0, 8) + "…";
      }
      btn.appendChild(tail);
      btn.addEventListener("click", () => {
        if (md5Input) md5Input.value = row.document || "";
        if (fileInput) fileInput.value = "";
        if (statusEl) statusEl.textContent = "Selected server sync row — Link & apply to attach progress.";
        md5Input?.focus();
      });
      candidateList.appendChild(btn);
    }
  }

  function showSteps(defs) {
    if (!stepsEl) return;
    stepsEl.classList.remove("hidden");
    stepsEl.innerHTML = defs
      .map(
        (s) =>
          `<div class="bp-kosync-step" data-step="${s.id}" data-label="${s.label}">${s.label}</div>`
      )
      .join("");
  }

  function setStepState(id, state, detail) {
    const el = stepsEl?.querySelector(`[data-step="${id}"]`);
    if (!el) return;
    el.classList.remove("done", "active", "error");
    if (state) el.classList.add(state);
    const base = el.getAttribute("data-label") || "";
    el.textContent = detail ? `${base} — ${detail}` : base;
    if (state === "active") activeStepId = id;
    else if (state === "error") activeStepId = id;
    else if (id === activeStepId && state === "done") activeStepId = null;
  }

  function setUploadProgress(ratio, label) {
    if (!progressBox || !progressFill || !progressLabel) return;
    progressBox.classList.remove("hidden");
    const pct = Math.max(0, Math.min(100, Math.round(ratio * 100)));
    progressFill.style.width = pct + "%";
    progressLabel.textContent = label || pct + "%";
  }

  function failStep(message) {
    if (activeStepId) setStepState(activeStepId, "error", "failed");
    if (statusEl) statusEl.textContent = message || "Something went wrong";
  }

  function closeModal() {
    modal?.classList.add("hidden");
    activeItem = null;
    resetStepsUi();
    if (statusEl) statusEl.textContent = "";
  }

  async function openKosyncLinkModal(item) {
    if (!modal || !item?.id) return;
    activeItem = item;
    resetStepsUi();
    if (titleEl) {
      titleEl.textContent = "KOReader sync — " + (item.title || item.filename || "Book");
    }
    if (md5Input) md5Input.value = "";
    if (fileInput) fileInput.value = "";
    if (statusEl) statusEl.textContent = "Loading…";
    candidatesBox?.classList.add("hidden");
    if (candidateList) candidateList.innerHTML = "";
    modal.classList.remove("hidden");
    const base = "/api/library/" + encodeURIComponent(item.id);
    try {
      const [rs, picks] = await Promise.all([
        window.BookPup.api(base + "/reading"),
        window.BookPup.api(base + "/kosync-link/candidates").catch(() => null),
      ]);
      if (kennelMd5) kennelMd5.textContent = rs.sync_fingerprint || "—";
      if (linkedMd5) linkedMd5.textContent = rs.kosync_document_id || "(none)";
      if (picks) renderCandidates(picks);
      if (statusEl) statusEl.textContent = "";
    } catch (err) {
      if (statusEl) statusEl.textContent = err.message || "Could not load sync info";
    }
    md5Input?.focus();
  }

  async function postLink(partialMd5) {
    const res = await fetch(
      "/api/library/" + encodeURIComponent(activeItem.id) + "/kosync-link",
      {
        method: "POST",
        headers: { ...authHeaders(), "Content-Type": "application/json" },
        body: JSON.stringify({ partial_md5: partialMd5 }),
      }
    );
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || res.statusText || "Link failed");
    return data;
  }

  async function linkByMd5(typed) {
    showSteps(MD5_STEPS);
    setStepState("validate", "active");
    if (!/^[0-9a-f]{32}$/.test(typed)) {
      setStepState("validate", "error");
      throw new Error("Enter a 32-character hex MD5 or choose a file to upload.");
    }
    setStepState("validate", "done");
    setStepState("link", "active");
    const data = await postLink(typed);
    setStepState("link", "done", data.kosync_document_id?.slice(0, 8) + "…");
    setStepState("kosync", "active");
    const hasKosync = data.kosync && Object.keys(data.kosync).length;
    if (hasKosync) {
      const pct = data.kosync.percentage;
      const detail =
        typeof pct === "number" ? Math.round(pct * 1000) / 10 + "% on server" : "found";
      setStepState("kosync", "done", detail);
    } else {
      setStepState("kosync", "done", "none yet — sync on device first");
    }
    setStepState("apply", "active");
    if (data.progress_applied) {
      const pct = data.kosync?.percentage;
      const detail = typeof pct === "number" ? Math.round(pct * 1000) / 10 + "%" : "applied";
      setStepState("apply", "done", detail);
    } else {
      setStepState("apply", "done", "nothing to apply");
    }
    return data;
  }

  async function uploadLinkChunked(file) {
    const BP = window.BookPup;
    const base = "/api/library/" + encodeURIComponent(activeItem.id) + "/kosync-link/session";
    showSteps(FILE_STEPS);
    setStepState("prepare", "active");
    const session = await BP.api(base, {
      method: "POST",
      body: JSON.stringify({ parts: [{ name: file.name, size: file.size }] }),
    });
    setStepState("prepare", "done");
    const chunkSize = session.chunk_size || 4 * 1024 * 1024;
    const total = session.total_bytes || file.size;
    const prefix = base + "/";
    let uploaded = 0;
    setStepState("upload", "active");
    let offset = 0;
    while (offset < file.size) {
      const end = Math.min(offset + chunkSize, file.size);
      const slice = file.slice(offset, end);
      const res = await fetch(prefix + encodeURIComponent(session.session_id) + "/chunk", {
        method: "POST",
        headers: {
          ...authHeaders(),
          "X-Bookpup-Part": file.name,
          "X-Bookpup-Offset": String(offset),
          "Content-Type": "application/octet-stream",
        },
        body: slice,
      });
      const text = await res.text();
      let chunk = {};
      try {
        chunk = text ? JSON.parse(text) : {};
      } catch {
        chunk = {};
      }
      if (!res.ok) {
        throw new Error((chunk && chunk.error) || res.statusText || "Chunk upload failed");
      }
      uploaded += slice.size;
      offset += slice.size;
      setUploadProgress(
        uploaded / total,
        "Uploading " + BP.bytes(uploaded) + " / " + BP.bytes(total)
      );
    }
    setStepState("upload", "done");
    setUploadProgress(1, "Processing…");
    setStepState("fingerprint", "active", "on server");
    const data = await BP.api(prefix + encodeURIComponent(session.session_id) + "/finish", {
      method: "POST",
      body: "{}",
    });
    setStepState("fingerprint", "done", (data.computed_partial_md5 || "").slice(0, 8) + "…");
    setStepState("link", "active");
    if (data.progress_applied) {
      const pct = data.kosync?.percentage;
      const detail = typeof pct === "number" ? Math.round(pct * 1000) / 10 + "% applied" : "linked";
      setStepState("link", "done", detail);
    } else if (data.kosync && Object.keys(data.kosync).length) {
      setStepState("link", "done", "linked — progress not applied");
    } else {
      setStepState("link", "done", "linked — run Progress sync on device");
    }
    clearProgressUi();
    return data;
  }

  async function submitLink() {
    if (!activeItem || !statusEl) return;
    statusEl.textContent = "";
    resetStepsUi();
    if (applyBtn) applyBtn.disabled = true;
    if (closeBtn) closeBtn.disabled = true;
    try {
      const typed = md5Input?.value?.trim().toLowerCase() || "";
      const file = fileInput?.files?.[0];
      let data;
      if (file) {
        data = await uploadLinkChunked(file);
        if (md5Input && data.computed_partial_md5) {
          md5Input.value = data.computed_partial_md5;
        }
      } else if (typed) {
        data = await linkByMd5(typed);
      } else {
        throw new Error("Enter a 32-character hex MD5 or choose a file to upload.");
      }
      const pct = data.kosync?.percentage;
      const label =
        data.progress_applied && typeof pct === "number"
          ? " — " + Math.round(pct * 1000) / 10 + "% applied"
          : data.kosync && Object.keys(data.kosync).length
            ? ""
            : " — run Progress sync on the device";
      const noSrv =
        data.kosync_progress_found === false
          ? " — no progress on server for this fingerprint yet; run Progress sync on the device"
          : "";
      window.BookPup?.showAppToast?.("KOReader", "Device file linked" + label + noSrv, "ok");
      if (linkedMd5) linkedMd5.textContent = data.kosync_document_id || data.computed_partial_md5 || "(none)";
      if (data.kosync_progress_found === false) {
        if (statusEl) {
          statusEl.textContent =
            "Linked fingerprint " +
            (data.kosync_document_id || "").slice(0, 8) +
            "… but kosync has no saved position yet. On the e-reader, open this same file and run Progress sync (or paste the device's partial MD5 if the upload was a different copy).";
        }
        window.BookPup?.renderLibrary?.();
        return;
      }
      setTimeout(() => {
        closeModal();
        window.BookPup?.renderLibrary?.();
      }, 600);
    } catch (err) {
      failStep(err?.message || String(err));
    } finally {
      if (applyBtn) applyBtn.disabled = false;
      if (closeBtn) closeBtn.disabled = false;
    }
  }

  closeBtn?.addEventListener("click", closeModal);
  applyBtn?.addEventListener("click", () => void submitLink());
  modal?.addEventListener("click", (ev) => {
    if (ev.target === modal) closeModal();
  });

  const BP = window.BookPup || (window.BookPup = {});
  BP.openKosyncLinkModal = openKosyncLinkModal;
})();