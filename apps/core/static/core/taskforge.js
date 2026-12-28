(() => {
  // ---- Mobile sidebar drawer ----
  const sidebar = document.getElementById("tf-sidebar");
  const backdrop = document.getElementById("tf-sidebar-backdrop");
  const openBtn = document.getElementById("tf-menu-open");
  const closeBtn = document.getElementById("tf-menu-close");

  const setDrawer = (open) => {
    if (!sidebar) return;
    sidebar.classList.toggle("is-open", open);
    backdrop?.classList.toggle("is-open", open);
    openBtn?.setAttribute("aria-expanded", String(open));
    document.body.style.overflow = open ? "hidden" : "";
  };
  openBtn?.addEventListener("click", () => setDrawer(true));
  closeBtn?.addEventListener("click", () => setDrawer(false));
  backdrop?.addEventListener("click", () => setDrawer(false));

  // ---- User avatar dropdown ----
  const userBtn = document.getElementById("tf-user-trigger");
  const userMenu = document.getElementById("tf-user-dropdown");
  userBtn?.addEventListener("click", (e) => {
    e.stopPropagation();
    const isOpen = userMenu?.classList.toggle("is-open");
    userBtn.setAttribute("aria-expanded", String(Boolean(isOpen)));
  });
  document.addEventListener("click", (e) => {
    if (userMenu && !userMenu.contains(e.target) && e.target !== userBtn) {
      userMenu.classList.remove("is-open");
      userBtn?.setAttribute("aria-expanded", "false");
    }
  });

  // ---- Command Palette (Ctrl+K / Cmd+K) ----
  const cmdModal = document.getElementById("tf-cmd-modal");
  const cmdInput = document.getElementById("tf-cmd-input");
  const cmdList = document.getElementById("tf-cmd-list");
  const cmdTrigger = document.getElementById("tf-search-trigger");

  const openCmd = () => {
    if (!cmdModal) return;
    cmdModal.hidden = false;
    cmdInput.value = "";
    filterCmd("");
    setTimeout(() => cmdInput?.focus(), 20);
  };
  const closeCmd = () => {
    if (cmdModal) cmdModal.hidden = true;
  };
  const filterCmd = (query) => {
    if (!cmdList) return;
    const q = query.trim().toLowerCase();
    let firstVisible = null;
    cmdList.querySelectorAll(".cmd-item").forEach((item) => {
      const text = (item.dataset.keywords || item.textContent).toLowerCase();
      const match = !q || text.includes(q);
      item.style.display = match ? "flex" : "none";
      item.classList.remove("is-selected");
      if (match && !firstVisible) firstVisible = item;
    });
    firstVisible?.classList.add("is-selected");
  };

  cmdTrigger?.addEventListener("click", openCmd);
  cmdInput?.addEventListener("input", (e) => filterCmd(e.target.value));
  cmdModal?.addEventListener("click", (e) => {
    if (e.target === cmdModal) closeCmd();
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      if (cmdModal) {
        e.preventDefault();
        cmdModal.hidden ? openCmd() : closeCmd();
      }
    } else if (e.key === "Escape") {
      closeCmd();
      setDrawer(false);
      userMenu?.classList.remove("is-open");
      if (tour && !tour.hidden) finishTour();
    } else if (cmdModal && !cmdModal.hidden && e.key === "Enter") {
      const sel = cmdList?.querySelector(".cmd-item.is-selected");
      if (sel?.href) {
        e.preventDefault();
        window.location.href = sel.href;
      }
    }
  });

  // ---- Guided workspace tour (preserves existing localStorage key) ----
  const tour = document.getElementById("tour");
  const finishTour = () => {
    if (!tour) return;
    tour.hidden = true;
    try { localStorage.setItem("tf-tour", "done"); } catch {}
  };
  if (tour) {
    const steps = [
      ["Your workspace starts here", "Add your company details so your team shares the right context."],
      ["Bring in your team", "Invite coworkers and give them the access they need."],
      ["Start from a sample", "Import the sample process list or your own CSV/XLSX."],
      ["Ready for what comes next", "Your setup is ready for automation discovery and AI drafts."]
    ];
    let i = 0;
    const show = () => {
      document.getElementById("tour-count").textContent = "STEP " + (i + 1) + " OF " + steps.length;
      document.getElementById("tour-title").textContent = steps[i][0];
      document.getElementById("tour-copy").textContent = steps[i][1];
      document.getElementById("tour-next").textContent = i === steps.length - 1 ? "Done" : "Next";
      tour.hidden = false;
    };
    document.getElementById("tour-open")?.addEventListener("click", () => { i = 0; show(); });
    document.getElementById("tour-next")?.addEventListener("click", () => {
      if (++i >= steps.length) finishTour();
      else show();
    });
    document.getElementById("tour-skip")?.addEventListener("click", finishTour);
    let tourDone = false;
    try { tourDone = localStorage.getItem("tf-tour") === "done"; } catch {}
    if (!tourDone) show();
  }

  // ---- Copy-to-clipboard buttons ----
  document.querySelectorAll("[data-copy-target]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const target = document.getElementById(btn.dataset.copyTarget);
      if (!target) return;
      const val = target.value ?? target.textContent;
      try {
        await navigator.clipboard.writeText(val);
        const orig = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(() => { btn.textContent = orig; }, 1600);
      } catch {
        target.select?.();
      }
    });
  });

  // ---- Loading feedback on submit ----
  const loader = document.getElementById("tf-top-loader");
  document.querySelectorAll("form").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (form.dataset.noLoader) return;
      const submitter = e.submitter;
      if (loader) loader.classList.add("is-active");
      if (submitter && !submitter.classList.contains("no-spinner") && submitter.type !== "button") {
        setTimeout(() => submitter.classList.add("is-loading"), 30);
      }
    });
  });

  // ---- Sinhala language swap & system theme resolution ----
  const lang = document.documentElement.lang || "en";
  if (lang === "si") {
    document.querySelectorAll("[data-si]").forEach((el) => {
      el.textContent = el.dataset.si;
    });
  }
  const theme = document.body.dataset.theme;
  if (theme === "system") {
    document.body.dataset.theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
})();
