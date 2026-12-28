(() => {
  const fragment = document.querySelector("[data-ops-fragment]");
  const status = document.getElementById("ops-refresh-status");
  if (fragment) {
    let busy = false;
    setInterval(async () => {
      if (document.hidden || busy || fragment.contains(document.activeElement)) return;
      busy = true;
      try {
        const response = await fetch(fragment.dataset.opsFragment, {credentials: "same-origin", cache: "no-store"});
        if (!response.ok || response.redirected) throw new Error("Refresh failed");
        fragment.innerHTML = await response.text();
        if (status) status.textContent = "Updated " + new Date().toLocaleTimeString();
      } catch (_) {
        if (status) status.textContent = "Unable to refresh. Reload the page to reconnect.";
      } finally { busy = false; }
    }, 20000);
  }
})();

