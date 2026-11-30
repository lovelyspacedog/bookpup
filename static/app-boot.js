(function (BP) {
  "use strict";
  const CSRF = BP.CSRF;
  const COVER_MAX_BYTES = BP.COVER_MAX_BYTES;
  let maintenancePoll = null;
  const MAINT_DISMISS_KEY = "bookpupMaintDismiss";

  function syncMaintenanceBanner(cfg) {
    const banner = document.getElementById("bp-maintenance-banner");
    const text = document.getElementById("bp-maintenance-banner-text");
    if (!banner || !text) return;
    if (cfg && cfg.maintenance_mode) {
      text.textContent =
        cfg.maintenance_message ||
        "Updates in progress — you may be signed out if the server restarts.";
      const dismissed = sessionStorage.getItem(MAINT_DISMISS_KEY) === "1";
      banner.classList.toggle("hidden", dismissed);
    } else {
      banner.classList.add("hidden");
      sessionStorage.removeItem(MAINT_DISMISS_KEY);
    }
  }

  function startMaintenancePoll() {
    if (maintenancePoll) return;
    maintenancePoll = setInterval(async () => {
      try {
        const c = await BP.fetchPublic("/api/config");
        syncMaintenanceBanner(c);
      } catch (_e) {
        /* offline */
      }
    }, 45000);
  }

  document.getElementById("bp-maintenance-banner-dismiss")?.addEventListener("click", () => {
    document.getElementById("bp-maintenance-banner")?.classList.add("hidden");
    sessionStorage.setItem(MAINT_DISMISS_KEY, "1");
  });

  async function boot() {
    try {
      const cfg = await BP.fetchPublic("/api/config");
      syncMaintenanceBanner(cfg);
      if (cfg && cfg.maintenance_mode) startMaintenancePoll();
      const loginUser = document.getElementById("login-user");
      if (cfg && cfg.username && loginUser && !loginUser.value) {
        loginUser.value = cfg.username;
      }
    } catch (_e) {
      /* offline */
    }
    try {
      const caps = await BP.fetchPublic("/api/capabilities");
      BP.state.coverImageSearchEnabled = !!(caps && caps.cover_image_search);
    } catch (_e) {
      BP.state.coverImageSearchEnabled = false;
    }
    const imgBtns = [
      document.getElementById("register-cover-images-btn"),
      document.getElementById("cover-modal-images-btn"),
    ];
    if (!BP.state.coverImageSearchEnabled) {
      imgBtns.forEach((btn) => {
        if (btn) btn.disabled = true;
      });
    }
    const token = sessionStorage.getItem("bookpupToken");
    if (token) {
      BP.state.authHeader = "Bearer " + token;
      try {
        await BP.api("/api/queue");
        BP.showApp();
        BP.scheduleQueueRefresh(8000);
        return;
      } catch (_e) {
        if (!navigator.onLine && BP.offlineBooks) {
          try {
            const metas = await BP.offlineBooks.listMeta();
            if (metas.length) {
              BP.state.offlineOnly = true;
              document.getElementById("login-screen")?.classList.add("hidden");
              document.getElementById("app-shell")?.classList.remove("hidden");
              const libTab = BP.tabButton?.("library");
              if (libTab) BP.activateTab?.(libTab);
              await BP.loadLibrary?.();
              BP.showAppToast?.(
                "Offline",
                "Server unreachable — opening books kept on this device.",
                "info"
              );
              return;
            }
          } catch {
            /* fall through */
          }
        }
        BP.showLogin("Your session wandered off. Come inside again.");
        return;
      }
    }
    BP.showLogin();
  }

  BP.bindSearchHistoryUx();
  BP.renderSearchHistoryUi();
  boot();
  // exports
  BP.boot = boot;
  BP.syncMaintenanceBanner = syncMaintenanceBanner;
})(window.BookPup);