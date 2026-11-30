(function () {
  "use strict";

  const modal = document.getElementById("lib-kosync-modal");
  const closeBtn = document.getElementById("lib-kosync-close");
  const kennelMd5 = document.getElementById("lib-kosync-kennel-md5");
  const linkedMd5 = document.getElementById("lib-kosync-linked-md5");
  const md5Input = document.getElementById("lib-kosync-md5");
  const fileInput = document.getElementById("lib-kosync-file");
  const statusEl = document.getElementById("lib-kosync-status");
  const applyBtn = document.getElementById("lib-kosync-apply");
  const titleEl = document.getElementById("lib-kosync-title");

  const CSRF = { "X-Bookpup": "1" };
  let activeItem = null;

  function authHeaders() {
    const h = window.BookPup?.state?.authHeader;
    return { ...CSRF, ...(h ? { Authorization: h } : {}) };
  }

  function closeModal() {
    modal?.classList.add("hidden");
    activeItem = null;
  }

  async function openKosyncLinkModal(item) {
    if (!modal || !item?.id) return;
    activeItem = item;
    if (titleEl) {
      titleEl.textContent = "KOReader sync — " + (item.title || item.filename || "Book");
    }
    if (md5Input) md5Input.value = "";
    if (fileInput) fileInput.value = "";
    if (statusEl) statusEl.textContent = "Loading…";
    modal.classList.remove("hidden");
    try {
      const rs = await window.BookPup.api("/api/library/" + encodeURIComponent(item.id) + "/reading");
      if (kennelMd5) kennelMd5.textContent = rs.sync_fingerprint || "—";
      if (linkedMd5) linkedMd5.textContent = rs.kosync_document_id || "(none)";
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

  async function uploadLink(file) {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch(
      "/api/library/" + encodeURIComponent(activeItem.id) + "/kosync-link",
      { method: "POST", headers: authHeaders(), body: fd }
    );
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || res.statusText || "Upload failed");
    return data;
  }

  async function submitLink() {
    if (!activeItem || !statusEl) return;
    statusEl.textContent = "Linking…";
    if (applyBtn) applyBtn.disabled = true;
    try {
      const typed = md5Input?.value?.trim().toLowerCase() || "";
      const file = fileInput?.files?.[0];
      let data;
      if (file) {
        data = await uploadLink(file);
        if (md5Input && data.computed_partial_md5) {
          md5Input.value = data.computed_partial_md5;
        }
      } else if (/^[0-9a-f]{32}$/.test(typed)) {
        data = await postLink(typed);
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
      window.BookPup?.showAppToast?.("KOReader", "Device file linked" + label, "ok");
      closeModal();
      window.BookPup?.renderLibrary?.();
    } catch (err) {
      statusEl.textContent = err?.message || String(err);
    } finally {
      if (applyBtn) applyBtn.disabled = false;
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