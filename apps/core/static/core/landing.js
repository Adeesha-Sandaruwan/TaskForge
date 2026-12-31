(() => {
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---- Scroll Progress Rail ----
  const progressBar = document.getElementById("tf-scroll-progress");
  const updateProgress = () => {
    if (!progressBar) return;
    const max = document.documentElement.scrollHeight - window.innerHeight;
    const pct = max > 0 ? Math.min(100, Math.max(0, (window.scrollY / max) * 100)) : 0;
    progressBar.style.width = pct.toFixed(2) + "%";
  };
  window.addEventListener("scroll", updateProgress, { passive: true });
  updateProgress();

  // ---- Scroll-Triggered Staggered Reveals ----
  const reveals = document.querySelectorAll(".tf-reveal");
  if (reducedMotion || !("IntersectionObserver" in window)) {
    reveals.forEach((el) => el.classList.add("is-visible"));
  } else {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.14, rootMargin: "0px 0px -36px 0px" }
    );
    reveals.forEach((el) => observer.observe(el));
  }

  // ---- Animated Number Counters ----
  const counters = document.querySelectorAll("[data-count-to]");
  const animateCounter = (el) => {
    const target = Number(el.dataset.countTo || 0);
    const suffix = el.dataset.countSuffix || "";
    if (reducedMotion) {
      el.textContent = target + suffix;
      return;
    }
    const duration = 1100;
    const start = performance.now();
    const tick = (now) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      el.textContent = Math.round(target * eased) + suffix;
      if (t < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  };

  if (counters.length) {
    if ("IntersectionObserver" in window && !reducedMotion) {
      const countObs = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              animateCounter(entry.target);
              countObs.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.45 }
      );
      counters.forEach((el) => countObs.observe(el));
    } else {
      counters.forEach(animateCounter);
    }
  }

  // ---- Hero Spotlight Follow + 3D Stage Tilt ----
  const hero = document.getElementById("tf-hero");
  const stageCard = document.getElementById("tf-stage-card");
  if (hero && !reducedMotion) {
    hero.addEventListener("pointermove", (e) => {
      const rect = hero.getBoundingClientRect();
      const xPct = ((e.clientX - rect.left) / rect.width) * 100;
      const yPct = ((e.clientY - rect.top) / rect.height) * 100;
      hero.style.setProperty("--hero-mx", xPct.toFixed(1) + "%");
      hero.style.setProperty("--hero-my", yPct.toFixed(1) + "%");

      if (stageCard && window.innerWidth > 960) {
        const sRect = stageCard.getBoundingClientRect();
        const cx = (e.clientX - (sRect.left + sRect.width / 2)) / (rect.width * 0.55);
        const cy = (e.clientY - (sRect.top + sRect.height / 2)) / (rect.height * 0.55);
        const rx = Math.max(-7, Math.min(7, -cy * 6));
        const ry = Math.max(-7, Math.min(7, cx * 6));
        stageCard.style.transform = `rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg)`;
      }
    });
    hero.addEventListener("pointerleave", () => {
      if (stageCard) stageCard.style.transform = "rotateX(0deg) rotateY(0deg)";
    });
  }

  // ---- Cursor-Tracked Glow on Bento Cards ----
  if (!reducedMotion) {
    document.querySelectorAll(".tf-bento-card").forEach((card) => {
      card.addEventListener("pointermove", (e) => {
        const r = card.getBoundingClientRect();
        card.style.setProperty("--mx", (e.clientX - r.left).toFixed(1) + "px");
        card.style.setProperty("--my", (e.clientY - r.top).toFixed(1) + "px");
      });
    });
  }

  // ---- Interactive Live Workflow Pipeline Switcher ----
  const stages = [
    {
      tag: "Stage 01 · Discovery",
      title: "Capture how work really flows across your team",
      desc: "Document owners, connected systems, inputs, outputs, handoffs, and bottlenecks in a versioned process catalog with visual flow previews and interview notes.",
      bullets: ["Immutable version history", "CSV / XLSX import", "Bottleneck signals"],
      mockTitle: "Invoice Approval Process",
      mockStatus: "Mapped · v3",
      rows: [
        ["Weekly volume", "140 items / wk"],
        ["Manual effort", "18 min / item"],
        ["Connected systems", "Gmail · Xero · Sheets"],
      ],
    },
    {
      tag: "Stage 02 · ROI Assessment",
      title: "Rank candidates with transparent, deterministic math",
      desc: "Turn operating metrics into clear priority scores blending value, readiness, effort, and risk—complete with pilot estimates and human-oversight flags.",
      bullets: ["40% value / 30% readiness", "Override assumptions", "Pilot comparison"],
      mockTitle: "Opportunity Score Breakdown",
      mockStatus: "Priority 92 / 100",
      rows: [
        ["Est. annual hours saved", "1,419 hrs"],
        ["Automatable share", "65% (Medium risk)"],
        ["Time to value", "14 days"],
      ],
    },
    {
      tag: "Stage 03 · Governed AI",
      title: "Draft SOPs and summaries from approved knowledge",
      desc: "Use AI to draft proposals and operating docs grounded strictly in workspace-approved sources, with clear citations and mandatory human review queues.",
      bullets: ["Source citations", "Human review queue", "Workspace-scoped"],
      mockTitle: "AI Draft Review Queue",
      mockStatus: "Awaiting Review",
      rows: [
        ["Source documents", "4 approved SOPs"],
        ["Draft type", "Automation brief"],
        ["Reviewer policy", "Admin approval"],
      ],
    },
    {
      tag: "Stage 04 · Safe Execution",
      title: "Simulate, approve, and monitor every automation run",
      desc: "Build step-by-step workflows in the visual studio, preview actions with zero side effects, require independent approvals, and keep emergency stops one click away.",
      bullets: ["Dry-run simulator", "Signed webhooks", "Emergency stop"],
      mockTitle: "Workflow Runtime Guard",
      mockStatus: "Simulation Ready",
      rows: [
        ["Approval stages", "2 independent reviewers"],
        ["Idempotency key", "Enabled"],
        ["Emergency pause", "Standing by"],
      ],
    },
  ];

  const pipeNodes = Array.from(document.querySelectorAll(".tf-pipe-node"));
  const pipeFill = document.getElementById("tf-pipe-fill");
  const pipeContent = document.getElementById("tf-pipe-content");
  const pipeMock = document.getElementById("tf-pipe-mock");

  if (pipeNodes.length && pipeContent && pipeMock) {
    let activeIdx = 0;
    let timer = null;

    const renderStage = (idx) => {
      const s = stages[idx];
      if (!s) return;
      activeIdx = idx;

      pipeNodes.forEach((n, i) => {
        n.classList.toggle("is-active", i === idx);
        n.setAttribute("aria-selected", String(i === idx));
      });
      if (pipeFill) {
        pipeFill.style.width = ((idx + 1) / stages.length) * 100 + "%";
      }

      pipeContent.classList.add("is-swapping");
      pipeMock.classList.add("is-swapping");

      window.setTimeout(() => {
        pipeContent.querySelector("[data-pipe-tag]").textContent = s.tag;
        pipeContent.querySelector("[data-pipe-title]").textContent = s.title;
        pipeContent.querySelector("[data-pipe-desc]").textContent = s.desc;
        pipeContent.querySelector("[data-pipe-bullets]").innerHTML = s.bullets
          .map((b) => `<span class="tf-pipe-bullet">${b}</span>`)
          .join("");

        pipeMock.querySelector("[data-mock-title]").textContent = s.mockTitle;
        pipeMock.querySelector("[data-mock-status]").textContent = s.mockStatus;
        pipeMock.querySelector("[data-mock-rows]").innerHTML = s.rows
          .map(([k, v]) => `<div class="tf-mock-row"><span>${k}</span><strong>${v}</strong></div>`)
          .join("");

        pipeContent.classList.remove("is-swapping");
        pipeMock.classList.remove("is-swapping");
      }, 170);
    };

    const startAuto = () => {
      if (reducedMotion) return;
      clearInterval(timer);
      timer = window.setInterval(() => {
        renderStage((activeIdx + 1) % stages.length);
      }, 5200);
    };

    pipeNodes.forEach((node, idx) => {
      node.addEventListener("click", () => {
        renderStage(idx);
        startAuto();
      });
    });

    const pipeSection = document.getElementById("how-it-works");
    pipeSection?.addEventListener("mouseenter", () => clearInterval(timer));
    pipeSection?.addEventListener("mouseleave", startAuto);

    renderStage(0);
    startAuto();
  }
})();
