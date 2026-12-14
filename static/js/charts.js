// SubPulse Interactive Chart.js Analytics Engine

const spCharts = {};

function getChartPalette() {
  const isDark = document.documentElement.getAttribute("data-theme") === "dark";
  return {
    text: isDark ? "#cbd5e1" : "#475569",
    grid: isDark ? "rgba(148, 163, 184, 0.12)" : "rgba(15, 23, 42, 0.08)",
  };
}

function destroyChartIfExists(key) {
  if (spCharts[key]) {
    spCharts[key].destroy();
    delete spCharts[key];
  }
}

async function loadAnalyticsCharts() {
  const container = document.getElementById("analyticsChartsContainer");
  if (!container || typeof Chart === "undefined") return;

  const catEl = document.getElementById("filterCategory");
  const startEl = document.getElementById("filterStartDate");
  const endEl = document.getElementById("filterEndDate");

  const params = new URLSearchParams();
  if (catEl && catEl.value) params.append("category_id", catEl.value);
  if (startEl && startEl.value) params.append("start_date", startEl.value);
  if (endEl && endEl.value) params.append("end_date", endEl.value);

  const res = await fetch(`/api/analytics/data?${params.toString()}`);
  if (!res.ok) return;
  const data = await res.json();
  const palette = getChartPalette();

  // 1. Monthly Subscription Expense Chart
  const monthlyCtx = document.getElementById("monthlyExpenseChart");
  if (monthlyCtx) {
    destroyChartIfExists("monthly");
    spCharts.monthly = new Chart(monthlyCtx, {
      type: "bar",
      data: {
        labels: data.monthly.labels,
        datasets: [
          {
            label: "Actual Paid",
            data: data.monthly.paid,
            backgroundColor: "rgba(79, 70, 229, 0.85)",
            borderRadius: 8,
          },
          {
            label: "Monthly Commitment",
            data: data.monthly.commitment,
            type: "line",
            borderColor: "#0ea5e9",
            backgroundColor: "rgba(14, 165, 233, 0.15)",
            borderWidth: 2.5,
            tension: 0.35,
            fill: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: palette.text } } },
        scales: {
          x: { ticks: { color: palette.text }, grid: { display: false } },
          y: { ticks: { color: palette.text }, grid: { color: palette.grid }, beginAtZero: true },
        },
      },
    });
  }

  // 2. Yearly Spending Projection Chart
  const yearlyCtx = document.getElementById("yearlySpendingChart");
  if (yearlyCtx) {
    destroyChartIfExists("yearly");
    spCharts.yearly = new Chart(yearlyCtx, {
      type: "line",
      data: {
        labels: data.yearly.labels,
        datasets: [
          {
            label: "Cumulative 12-Month Spend",
            data: data.yearly.cumulative,
            borderColor: "#10b981",
            backgroundColor: "rgba(16, 185, 129, 0.16)",
            borderWidth: 3,
            tension: 0.3,
            fill: true,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: palette.text } } },
        scales: {
          x: { ticks: { color: palette.text }, grid: { display: false } },
          y: { ticks: { color: palette.text }, grid: { color: palette.grid }, beginAtZero: true },
        },
      },
    });
  }

  // 3. Category-wise Expense Pie/Doughnut Chart
  const catCtx = document.getElementById("categoryPieChart");
  if (catCtx) {
    destroyChartIfExists("category");
    spCharts.category = new Chart(catCtx, {
      type: "doughnut",
      data: {
        labels: data.category.labels.length ? data.category.labels : ["No Active Data"],
        datasets: [
          {
            data: data.category.values.length ? data.category.values : [1],
            backgroundColor: data.category.colors.length
              ? data.category.colors
              : ["#94a3b8"],
            borderWidth: 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "62%",
        plugins: {
          legend: {
            position: "bottom",
            labels: { color: palette.text, padding: 14 },
          },
        },
      },
    });
  }

  // 4. Subscription Cost Comparison Bar Chart
  const compCtx = document.getElementById("costComparisonChart");
  if (compCtx) {
    destroyChartIfExists("comparison");
    spCharts.comparison = new Chart(compCtx, {
      type: "bar",
      data: {
        labels: data.comparison.labels,
        datasets: [
          {
            label: "Monthly Equivalent",
            data: data.comparison.monthly,
            backgroundColor: "rgba(139, 92, 246, 0.85)",
            borderRadius: 6,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: palette.text } } },
        scales: {
          x: { ticks: { color: palette.text }, grid: { color: palette.grid }, beginAtZero: true },
          y: { ticks: { color: palette.text }, grid: { display: false } },
        },
      },
    });
  }

  // 5. Payment History Status Chart
  const payCtx = document.getElementById("paymentHistoryChart");
  if (payCtx) {
    destroyChartIfExists("paymentStatus");
    const statusColors = {
      Paid: "#10b981",
      Pending: "#f59e0b",
      Overdue: "#ef4444",
      Failed: "#64748b",
    };
    spCharts.paymentStatus = new Chart(payCtx, {
      type: "bar",
      data: {
        labels: data.payment_status.labels,
        datasets: [
          {
            label: "Payment Volume by Status",
            data: data.payment_status.values,
            backgroundColor: data.payment_status.labels.map(
              (lbl) => statusColors[lbl] || "#6366f1"
            ),
            borderRadius: 8,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: palette.text }, grid: { display: false } },
          y: { ticks: { color: palette.text }, grid: { color: palette.grid }, beginAtZero: true },
        },
      },
    });
  }
}

document.addEventListener("DOMContentLoaded", () => {
  loadAnalyticsCharts();

  const filterForm = document.getElementById("analyticsFilterForm");
  if (filterForm) {
    filterForm.addEventListener("submit", (e) => {
      e.preventDefault();
      loadAnalyticsCharts();
    });
  }

  const resetBtn = document.getElementById("resetAnalyticsFilter");
  if (resetBtn && filterForm) {
    resetBtn.addEventListener("click", () => {
      filterForm.reset();
      loadAnalyticsCharts();
    });
  }

  window.addEventListener("subpulse:themeChanged", () => {
    loadAnalyticsCharts();
  });
});
