/**
 * dashboard.js — Civic Planner AI
 * -------------------------------------------------------------
 * Stat cards, Chart.js visualizations, recent proposals table.
 * -------------------------------------------------------------
 */
(function () {
  "use strict";

  let initialized = false;
  const charts = {};

  function statCardHtml(num, label, accent) {
    return `<div class="card stat-card${accent ? " accent" : ""}"><div class="num">${num}</div><div class="label">${label}</div></div>`;
  }

  async function renderStats() {
    const summary = await window.CivicAPI.getDashboardSummary();
    const grid = document.getElementById("statGrid");
    grid.innerHTML = [
      statCardHtml(summary.total_proposals, "Total Proposals", true),
      statCardHtml(summary.highly_recommended || 0, "Highly Recommended"),
      statCardHtml(summary.recommended || 0, "Recommended"),
      statCardHtml(summary.needs_further_study || 0, "Needs Further Study"),
      statCardHtml(summary.not_recommended || 0, "Not Recommended"),
      statCardHtml(summary.avg_suitability, "Avg. Suitability"),
      statCardHtml(summary.avg_accessibility || 0, "Avg. Accessibility"),
      statCardHtml(summary.avg_confidence || 0, "Avg. Confidence"),
    ].join("");
  }

  function baseChartOptions(extra) {
    return Object.assign({
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { font: { family: "Inter", size: 11 } } },
        y: { grid: { color: "#DCE6F5" }, ticks: { font: { family: "IBM Plex Mono", size: 10 } } },
      },
    }, extra || {});
  }

  async function renderCharts() {
    const data = await window.CivicAPI.getDashboardCharts();
    Object.values(charts).forEach((chart) => chart.destroy());

    charts.byType = new Chart(document.getElementById("chartByType"), {
      type: "bar",
      data: {
        labels: data.by_type.labels,
        datasets: [{ data: data.by_type.data, backgroundColor: "#2563EB", borderRadius: 8, maxBarThickness: 34 }],
      },
      options: baseChartOptions(),
    });

    charts.risk = new Chart(document.getElementById("chartRisk"), {
      type: "doughnut",
      data: {
        labels: data.risk_distribution.labels,
        datasets: [{ data: data.risk_distribution.data, backgroundColor: ["#16A34A", "#D97706", "#DC2626"], borderWidth: 0 }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { font: { family: "Inter", size: 12 }, boxWidth: 10 } } },
      },
    });

    charts.benefit = new Chart(document.getElementById("chartBenefit"), {
      type: "bar",
      data: {
        labels: data.community_benefit.labels,
        datasets: [{ data: data.community_benefit.data, backgroundColor: "#06B6D4", borderRadius: 8, maxBarThickness: 34 }],
      },
      options: baseChartOptions(),
    });

    charts.env = new Chart(document.getElementById("chartEnv"), {
      type: "bar",
      data: {
        labels: data.recommendation_distribution.labels,
        datasets: [{
          data: data.recommendation_distribution.data,
          borderColor: "#2563EB",
          backgroundColor: "rgba(37, 99, 235, 0.08)",
          borderRadius: 8,
          maxBarThickness: 34,
        }],
      },
      options: baseChartOptions(),
    });
  }

  async function renderRecentTable() {
    const proposals = await window.CivicAPI.getProposals();
    const tbody = document.getElementById("recentTableBody");
    tbody.innerHTML = proposals.slice(0, 6).map((p) => {
      const rec = window.CivicUI.recommendationMeta(p.recommendation);
      return `
        <tr>
          <td>${window.CivicUI.escapeHtml(p.address)}</td>
          <td>${window.CivicUI.projectTypeLabel(p.project_type)}</td>
          <td class="table-suitability">${p.scores.suitability}</td>
          <td>${window.CivicUI.badgeHtml(p.risk_level, window.CivicUI.riskTone(p.risk_level))}</td>
          <td>${window.CivicUI.badgeHtml(rec.label, rec.tone)}</td>
        </tr>
      `;
    }).join("");
  }

  async function refresh() {
    await Promise.all([renderStats(), renderCharts(), renderRecentTable()]);
  }

  async function init() {
    if (initialized) return;
    initialized = true;
    await refresh();
  }

  document.addEventListener("civic:view-shown", (e) => {
    if (e.detail.name === "dashboard") init();
  });

  document.addEventListener("civic:data-updated", () => {
    if (initialized) refresh();
  });
})();
