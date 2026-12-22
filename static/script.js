document.addEventListener("DOMContentLoaded", () => {
  const themeToggle = document.getElementById("themeToggle");
  const applyTheme = (isDark) => {
    document.body.classList.toggle("dark-mode", isDark);
    if (themeToggle) themeToggle.textContent = isDark ? "Light Mode" : "Dark Mode";
  };
  applyTheme(localStorage.getItem("theme") === "dark");

  if (themeToggle) {
    themeToggle.addEventListener("click", () => {
      const nextDark = !document.body.classList.contains("dark-mode");
      localStorage.setItem("theme", nextDark ? "dark" : "light");
      applyTheme(nextDark);
    });
  }

  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".btn, .filter-chip");
    if (!btn) return;
    const rect = btn.getBoundingClientRect();
    const dot = document.createElement("span");
    const size = Math.max(rect.width, rect.height);
    dot.className = "ripple-dot";
    dot.style.width = dot.style.height = `${size}px`;
    dot.style.left = `${e.clientX - rect.left - size / 2}px`;
    dot.style.top = `${e.clientY - rect.top - size / 2}px`;
    btn.appendChild(dot);
    setTimeout(() => dot.remove(), 650);
  });

  const cards = document.querySelectorAll(".card");
  cards.forEach((card, i) => {
    card.classList.add("reveal");
    card.style.transitionDelay = `${Math.min(i * 65, 420)}ms`;
  });

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-visible");
        entry.target.querySelectorAll("[data-fill]").forEach((bar) => {
          bar.style.width = bar.dataset.fill;
        });
        observer.unobserve(entry.target);
      });
    },
    { threshold: 0.12 }
  );
  cards.forEach((card) => observer.observe(card));

  const searchInput = document.getElementById("candidateSearch");
  const chips = document.querySelectorAll(".filter-chip[data-position]");
  const candidateCards = document.querySelectorAll(".candidate-card");
  let activePosition = "ALL";

  const filterCandidates = () => {
    const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
    candidateCards.forEach((card) => {
      const pos = card.dataset.position || "";
      const text = card.textContent.toLowerCase();
      const matchPos = activePosition === "ALL" || pos === activePosition;
      const matchText = !q || text.includes(q);
      card.style.display = matchPos && matchText ? "" : "none";
    });
  };

  if (searchInput) searchInput.addEventListener("input", filterCandidates);
  chips.forEach((chip) => {
    chip.addEventListener("click", () => {
      chips.forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      activePosition = chip.dataset.position;
      filterCandidates();
    });
  });

  document.querySelectorAll("[data-count]").forEach((el) => {
    const target = Number(el.dataset.count || 0);
    const start = performance.now();
    const duration = 850;
    const step = (now) => {
      const progress = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = Math.round(target * eased);
      if (progress < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });

  const countdownEl = document.getElementById("electionCountdown");
  if (countdownEl) {
    const status = (countdownEl.dataset.status || "open").toLowerCase();
    const hours = Number(countdownEl.dataset.durationHours || 6);
    const storageKey = "election_end_timestamp";

    if (status === "closed") {
      countdownEl.innerHTML = "Countdown: <strong>Election Closed</strong>";
    } else if (status === "paused") {
      countdownEl.innerHTML = "Countdown: <strong>Voting Paused</strong>";
    } else {
      let endTime = Number(localStorage.getItem(storageKey));
      if (!endTime || endTime <= Date.now()) {
        endTime = Date.now() + hours * 60 * 60 * 1000;
        localStorage.setItem(storageKey, String(endTime));
      }

      const renderTimer = () => {
        const remaining = Math.max(0, endTime - Date.now());
        if (remaining === 0) {
          countdownEl.innerHTML = "Countdown: <strong>Time Expired</strong>";
          return;
        }
        const totalSec = Math.floor(remaining / 1000);
        const h = String(Math.floor(totalSec / 3600)).padStart(2, "0");
        const m = String(Math.floor((totalSec % 3600) / 60)).padStart(2, "0");
        const s = String(totalSec % 60).padStart(2, "0");
        countdownEl.innerHTML = `Countdown: <strong>${h}h ${m}m ${s}s</strong> remaining`;
      };

      renderTimer();
      setInterval(renderTimer, 1000);
    }
  }

  document.addEventListener("click", async (e) => {
    const btn = e.target.closest(".copy-receipt-btn");
    if (!btn) return;
    const code = btn.dataset.receipt || "";
    if (!code) return;

    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(code);
      } else {
        const ta = document.createElement("textarea");
        ta.value = code;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        ta.remove();
      }
      btn.textContent = "Copied!";
    } catch {
      btn.textContent = "Copy Failed";
    }
    setTimeout(() => { btn.textContent = "Copy Receipt"; }, 1800);
  });
});