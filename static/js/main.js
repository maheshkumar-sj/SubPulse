// SubPulse Core Frontend Interactivity

document.addEventListener("DOMContentLoaded", () => {
  initSidebarToggle();
  initThemeToggle();
  initConfirmModal();
  initFlashToasts();
  initSubscriptionCostPreview();
  initSavingsCalculator();
});

function initSidebarToggle() {
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  const toggleBtn = document.getElementById("sidebarToggleBtn");

  if (!sidebar || !toggleBtn) return;

  const closeSidebar = () => {
    sidebar.classList.remove("open");
    if (backdrop) backdrop.classList.remove("show");
  };

  toggleBtn.addEventListener("click", () => {
    sidebar.classList.toggle("open");
    if (backdrop) backdrop.classList.toggle("show");
  });

  if (backdrop) {
    backdrop.addEventListener("click", closeSidebar);
  }
}

function initThemeToggle() {
  const html = document.documentElement;
  const saved = localStorage.getItem("subpulse-theme");
  if (saved === "dark" || saved === "light") {
    html.setAttribute("data-theme", saved);
  }

  const updateIcons = (theme) => {
    document.querySelectorAll(".theme-toggle-icon").forEach((icon) => {
      icon.className =
        theme === "dark"
          ? "bi bi-sun-fill theme-toggle-icon"
          : "bi bi-moon-stars-fill theme-toggle-icon";
    });
  };

  updateIcons(html.getAttribute("data-theme") || "light");

  document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const current = html.getAttribute("data-theme") === "dark" ? "dark" : "light";
      const next = current === "dark" ? "light" : "dark";
      html.setAttribute("data-theme", next);
      localStorage.setItem("subpulse-theme", next);
      updateIcons(next);

      // Persist to backend if user is logged in (CSRF meta present)
      const csrfMeta = document.querySelector('meta[name="csrf-token"]');
      const isAuth = document.body.dataset.authenticated === "true";
      if (isAuth && csrfMeta) {
        try {
          await fetch("/api/theme", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRFToken": csrfMeta.getAttribute("content"),
            },
            body: JSON.stringify({ theme: next }),
          });
        } catch (err) {
          console.debug("Theme sync skipped:", err);
        }
      }
      window.dispatchEvent(new CustomEvent("subpulse:themeChanged", { detail: { theme: next } }));
    });
  });
}

function initConfirmModal() {
  const modalEl = document.getElementById("confirmActionModal");
  if (!modalEl || typeof bootstrap === "undefined") return;

  const modal = new bootstrap.Modal(modalEl);
  const titleEl = document.getElementById("confirmModalTitle");
  const bodyEl = document.getElementById("confirmModalBody");
  const submitBtn = document.getElementById("confirmModalSubmit");
  let pendingForm = null;

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      pendingForm = form;
      titleEl.textContent = form.dataset.confirmTitle || "Confirm Action";
      bodyEl.textContent = form.dataset.confirm || "Are you sure you want to proceed?";
      submitBtn.className = `btn ${form.dataset.confirmBtnClass || "btn-danger"}`;
      submitBtn.textContent = form.dataset.confirmBtnText || "Confirm";
      modal.show();
    });
  });

  submitBtn.addEventListener("click", () => {
    if (pendingForm) {
      modal.hide();
      pendingForm.submit();
      pendingForm = null;
    }
  });
}

function initFlashToasts() {
  if (typeof bootstrap === "undefined") return;
  document.querySelectorAll(".toast").forEach((toastEl) => {
    const toast = new bootstrap.Toast(toastEl, { delay: 4500 });
    toast.show();
  });
}

function initSubscriptionCostPreview() {
  const amountInput = document.getElementById("subAmountInput");
  const freqSelect = document.getElementById("subFrequencySelect");
  const monthlyOut = document.getElementById("previewMonthlyCost");
  const yearlyOut = document.getElementById("previewYearlyCost");

  if (!amountInput || !freqSelect || !monthlyOut || !yearlyOut) return;

  const multipliers = {
    Daily: 365.0,
    Weekly: 52.0,
    Monthly: 12.0,
    Quarterly: 4.0,
    "Half-yearly": 2.0,
    Yearly: 1.0,
  };

  const recalc = () => {
    const amount = parseFloat(amountInput.value) || 0;
    const freq = freqSelect.value || "Monthly";
    const yearly = amount * (multipliers[freq] || 12.0);
    const monthly = yearly / 12.0;
    const currency = amountInput.dataset.currency || "₹";
    monthlyOut.textContent = `${currency}${monthly.toLocaleString("en-IN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
    yearlyOut.textContent = `${currency}${yearly.toLocaleString("en-IN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
  };

  amountInput.addEventListener("input", recalc);
  freqSelect.addEventListener("change", recalc);
  recalc();
}

function initSavingsCalculator() {
  const checkboxes = document.querySelectorAll(".savings-sim-check");
  const monthlyEl = document.getElementById("simSavingsMonthly");
  const yearlyEl = document.getElementById("simSavingsYearly");
  const countEl = document.getElementById("simSelectedCount");

  if (!checkboxes.length || !monthlyEl || !yearlyEl) return;

  const currency = monthlyEl.dataset.currency || "₹";

  const updateSavings = () => {
    let monthlyTotal = 0;
    let yearlyTotal = 0;
    let count = 0;
    checkboxes.forEach((cb) => {
      if (cb.checked) {
        monthlyTotal += parseFloat(cb.dataset.monthly || "0");
        yearlyTotal += parseFloat(cb.dataset.yearly || "0");
        count += 1;
      }
    });
    monthlyEl.textContent = `${currency}${monthlyTotal.toLocaleString("en-IN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
    yearlyEl.textContent = `${currency}${yearlyTotal.toLocaleString("en-IN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
    if (countEl) countEl.textContent = `${count} selected`;
  };

  checkboxes.forEach((cb) => cb.addEventListener("change", updateSavings));
  updateSavings();
}
