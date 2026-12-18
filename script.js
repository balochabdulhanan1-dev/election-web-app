document.addEventListener("DOMContentLoaded", () => {
  const staggerEls = document.querySelectorAll(".stagger-item");
  staggerEls.forEach((el, idx) => {
    const delayMs = Math.min(idx * 55, 440);
    el.style.setProperty("--stagger-delay", `${delayMs}ms`);
  });

  const revealElement = (el) => el.classList.add("is-shown");

  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            revealElement(entry.target);
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.06, rootMargin: "0px 0px -20px 0px" }
    );
    staggerEls.forEach((el) => observer.observe(el));
    setTimeout(() => staggerEls.forEach(revealElement), 850);
  } else {
    staggerEls.forEach(revealElement);
  }

  document.querySelectorAll(".tilt-item").forEach((wrapper) => {
    const card = wrapper.querySelector(".heavy-card");
    if (!card || card.classList.contains("is-locked")) return;

    wrapper.addEventListener("pointermove", (e) => {
      const rect = wrapper.getBoundingClientRect();
      const px = (e.clientX - rect.left) / rect.width - 0.5;
      const py = (e.clientY - rect.top) / rect.height - 0.5;
      card.style.setProperty("--ry", `${(px * 12).toFixed(2)}deg`);
      card.style.setProperty("--rx", `${(-py * 12).toFixed(2)}deg`);
    });

    wrapper.addEventListener("pointerleave", () => {
      card.style.setProperty("--rx", "0deg");
      card.style.setProperty("--ry", "0deg");
    });
  });

  const ballotForm = document.getElementById("ballotForm");
  const counterEl = document.getElementById("selectionCounter");
  const feedbackEl = document.getElementById("formFeedback");

  if (ballotForm) {
    const updateSelectionCount = () => {
      if (!counterEl) return;
      const radioGroups = new Set();
      ballotForm.querySelectorAll('input[type="radio"]:not(:disabled)').forEach((r) => radioGroups.add(r.name));

      let selectedCount = 0;
      radioGroups.forEach((groupName) => {
        if (ballotForm.querySelector(`input[name="${groupName}"]:not(:disabled):checked`)) {
          selectedCount += 1;
        }
      });

      counterEl.textContent = `${selectedCount} of ${radioGroups.size} eligible positions selected`;
      counterEl.classList.remove("pulse-pop");
      void counterEl.offsetWidth;
      counterEl.classList.add("pulse-pop");
    };

    ballotForm.querySelectorAll('input[type="radio"]:not(:disabled)').forEach((radio) => {
      radio.addEventListener("change", () => {
        if (feedbackEl) feedbackEl.textContent = "";
        updateSelectionCount();
      });
    });

    updateSelectionCount();

    ballotForm.addEventListener("submit", (e) => {
      const anySelected = ballotForm.querySelector('input[type="radio"]:not(:disabled):checked');
      if (!anySelected) {
        e.preventDefault();
        if (feedbackEl) {
          feedbackEl.textContent = "Please select at least one candidate to submit your vote.";
          feedbackEl.classList.remove("shake");
          void feedbackEl.offsetWidth;
          feedbackEl.classList.add("shake");
        }
      }
    });
  }

  const progressFills = document.querySelectorAll(".progress-fill");
  if (progressFills.length > 0) {
    requestAnimationFrame(() => {
      setTimeout(() => {
        progressFills.forEach((bar) => {
          const row = bar.closest(".bar-row");
          const idx = row ? parseInt(row.getAttribute("data-cand-index") || "0", 10) : 0;
          const targetWidth = bar.getAttribute("data-width") || "0";
          bar.style.transitionDelay = `${(idx * 0.11 + 0.22).toFixed(2)}s`;
          bar.style.width = `${targetWidth}%`;
        });
      }, 120);
    });
  }

  document.querySelectorAll(".count-up").forEach((el) => {
    const target = parseInt(el.getAttribute("data-target") || "0", 10);
    const duration = 850;
    const startTime = performance.now();

    const tick = (now) => {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = Math.round(eased * target).toString();
      if (progress < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });

  const searchInput = document.getElementById("candidateSearch");
  const filterChips = document.querySelectorAll(".filter-chip");
  const positionSections = document.querySelectorAll(".position-section");
  const emptyFilterMsg = document.getElementById("emptyFilterMsg");

  if (positionSections.length > 0 && (searchInput || filterChips.length > 0)) {
    let activePosition = "ALL";

    const applyFilters = () => {
      const query = searchInput ? searchInput.value.trim().toLowerCase() : "";
      let visibleCardsTotal = 0;

      positionSections.forEach((section) => {
        const posName = section.getAttribute("data-position") || "";
        const matchesPos = activePosition === "ALL" || posName === activePosition;
        const cards = section.querySelectorAll(".candidate-wrapper");
        let visibleInSection = 0;

        cards.forEach((card) => {
          const haystack = card.getAttribute("data-search") || "";
          const show = matchesPos && (!query || haystack.includes(query));
          card.style.display = show ? "" : "none";
          if (show) {
            visibleInSection += 1;
            visibleCardsTotal += 1;
          }
        });

        section.style.display = visibleInSection > 0 ? "" : "none";
      });

      if (emptyFilterMsg) emptyFilterMsg.hidden = visibleCardsTotal > 0;
    };

    if (searchInput) searchInput.addEventListener("input", applyFilters);
    filterChips.forEach((chip) => {
      chip.addEventListener("click", () => {
        filterChips.forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        activePosition = chip.getAttribute("data-filter") || "ALL";
        applyFilters();
      });
    });
  }

  if (typeof Chart !== "undefined") {
    const palette = ["rgba(56, 189, 248, 0.88)", "rgba(129, 140, 248, 0.88)", "rgba(192, 132, 252, 0.88)", "rgba(251, 191, 36, 0.88)", "rgba(52, 211, 153, 0.88)"];
    const borderPalette = ["#38bdf8", "#818cf8", "#c084fc", "#fbbf24", "#34d399"];

    document.querySelectorAll(".election-bar-chart").forEach((canvas) => {
      const labels = JSON.parse(canvas.getAttribute("data-labels") || "[]");
      const votes = JSON.parse(canvas.getAttribute("data-votes") || "[]");

      new Chart(canvas, {
        type: "bar",
        data: {
          labels,
          datasets: [{
            label: "Votes",
            data: votes,
            backgroundColor: labels.map((_, i) => palette[i % palette.length]),
            borderColor: labels.map((_, i) => borderPalette[i % borderPalette.length]),
            borderWidth: 1.5,
            borderRadius: 10,
            maxBarThickness: 48,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: { duration: 1300, easing: "easeOutQuart" },
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: "#cbd5e1", font: { weight: "600" } }, grid: { display: false } },
            y: { beginAtZero: true, ticks: { color: "#94a3b8", precision: 0 }, grid: { color: "rgba(148, 163, 184, 0.12)" } },
          },
        },
      });
    });

    document.querySelectorAll(".election-doughnut-chart").forEach((canvas) => {
      const labels = JSON.parse(canvas.getAttribute("data-labels") || "[]");
      const percentages = JSON.parse(canvas.getAttribute("data-percentages") || "[]");
      const hasVotes = percentages.some((p) => p > 0);

      new Chart(canvas, {
        type: "doughnut",
        data: {
          labels: hasVotes ? labels : ["No Votes Yet"],
          datasets: [{
            data: hasVotes ? percentages : [100],
            backgroundColor: hasVotes ? labels.map((_, i) => palette[i % palette.length]) : ["rgba(148, 163, 184, 0.2)"],
            borderColor: "#060913",
            borderWidth: 2,
            hoverOffset: 10,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "62%",
          animation: { animateRotate: true, animateScale: true, duration: 1350, easing: "easeOutQuart" },
          plugins: {
            legend: { position: "bottom", labels: { color: "#cbd5e1", padding: 14, usePointStyle: true } },
            tooltip: { callbacks: { label: (ctx) => (hasVotes ? ` ${ctx.label}: ${ctx.parsed}%` : " No votes recorded yet") } },
          },
        },
      });
    });
  }
});