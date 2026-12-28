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
  const run = document.querySelector("[data-run-status]");
  if (run) {
    const refreshStatus = document.getElementById("run-refresh-status");
    let busy = false;
    const refresh = async () => {
      if (document.hidden || busy) return;
      busy = true;
      try {
        const response = await fetch(run.dataset.runStatus, {credentials: "same-origin", cache: "no-store"});
        if (!response.ok || response.redirected) throw new Error("Refresh failed");
        const data = await response.json();
        const state = document.getElementById("run-state");
        state.textContent = data.state; state.className = "ops-state ops-state--" + data.state;
        document.getElementById("run-attempts").textContent = "Attempts: " + data.attempts + " / " + data.max_attempts;
        const error = document.getElementById("run-error");
        error.textContent = data.error; error.hidden = !data.error;
        const list = document.getElementById("run-steps");
        list.replaceChildren();
        for (const step of data.steps) {
          const row = document.createElement("li");
          const title = document.createElement("b"); title.textContent = step.step;
          const label = document.createElement("small"); label.textContent = step.type + " · " + step.status;
          row.append(title, label);
          if (step.explanation) { const p = document.createElement("p"); p.textContent = step.explanation; row.append(p); }
          list.append(row);
        }
        if (!data.steps.length) { const row = document.createElement("li"); row.textContent = "No step results recorded yet."; list.append(row); }
        refreshStatus.textContent = "Updated " + new Date().toLocaleTimeString();
        if (["succeeded", "failed", "cancelled"].includes(data.state)) clearInterval(timer);
      } catch (_) { refreshStatus.textContent = "Unable to refresh. Reload to reconnect."; }
      finally { busy = false; }
    };
    const timer = setInterval(refresh, 10000);
  }
})();

