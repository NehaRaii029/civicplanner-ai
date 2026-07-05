/**
 * compare.js — Civic Planner AI
 * -------------------------------------------------------------
 * Head-to-head proposal comparison view.
 * -------------------------------------------------------------
 */
(function () {
  "use strict";

  let initialized = false;
  let allProposals = [];

  const METRICS = [
    ["accessibility", "Accessibility"],
    ["community_benefit", "Community Benefit"],
    ["environmental_impact", "Environmental Impact"],
    ["traffic_impact", "Traffic Impact"],
    ["economic_impact", "Economic Impact"],
    ["cost_effectiveness", "Cost Effectiveness"],
  ];

  function optionLabel(p) {
    return `${p.address} — ${window.CivicUI.projectTypeLabel(p.project_type)} (#${p.id})`;
  }

  function populateSelectors() {
    const selA = document.getElementById("compareSelectA");
    const selB = document.getElementById("compareSelectB");
    const optionsHtml = allProposals.map((p) => `<option value="${p.id}">${optionLabel(p)}</option>`).join("");
    selA.innerHTML = optionsHtml;
    selB.innerHTML = optionsHtml;
    if (allProposals.length > 1) selB.selectedIndex = 1;
  }

  function metricRowHtml(label, value) {
    if (typeof value !== "number" || Number.isNaN(value)) {
      return `
        <div class="compare-metric-row">
          <div class="compare-metric-label">${label}</div>
          <div class="compare-metric-bar"><div class="compare-metric-fill" style="width:100%;"></div></div>
          <div class="compare-metric-val">${window.CivicUI.escapeHtml(String(value || "N/A"))}</div>
        </div>
      `;
    }
    return `
      <div class="compare-metric-row">
        <div class="compare-metric-label">${label}</div>
        <div class="compare-metric-bar"><div class="compare-metric-fill" style="width:${value}%;"></div></div>
        <div class="compare-metric-val">${Math.round(value)}</div>
      </div>
    `;
  }

  function proposalCardHtml(p, isWinner) {
    const rec = window.CivicUI.recommendationMeta(p.recommendation);
    return `
      <div class="card compare-card${isWinner ? " winner" : ""}">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:12px;">
          <div>
            <div style="font-family:var(--font-display); font-weight:700; font-size:1.05rem;">${window.CivicUI.escapeHtml(p.address)}</div>
            <div style="font-size:0.8rem; color:var(--ink-soft); margin-top:2px;">${window.CivicUI.projectTypeLabel(p.project_type)} · ${window.CivicUI.formatCurrency(p.budget)}</div>
          </div>
          ${isWinner ? '<span class="badge badge-success"><span class="badge-dot"></span>Stronger Fit</span>' : ""}
        </div>
        <div style="display:flex; align-items:center; gap:12px; margin-bottom:16px;">
          <div class="mono" style="font-size:1.8rem; font-weight:700; color:var(--primary-dark);">${p.scores.suitability}</div>
          <div style="font-size:0.78rem; color:var(--ink-soft);">Suitability<br/>${window.CivicUI.badgeHtml(rec.label, rec.tone)}</div>
        </div>
        ${METRICS.map(([key, label]) => metricRowHtml(label, p.scores[key])).join("")}
      </div>
    `;
  }

  async function runCompare() {
    const idA = document.getElementById("compareSelectA").value;
    const idB = document.getElementById("compareSelectB").value;
    const resultEl = document.getElementById("compareResult");

    if (!idA || !idB) return;
    if (idA === idB) {
      resultEl.innerHTML = `<div class="card empty-state"><p>Choose two different proposals to compare.</p></div>`;
      return;
    }

    resultEl.innerHTML = `
      <div class="card loading-panel" style="padding:48px 24px;">
        <div class="radar"><div class="radar-ring r1"></div><div class="radar-ring r2"></div></div>
        <div class="loading-steps"><div class="loading-step active">→ Comparing accessibility, risk, and community benefit…</div></div>
      </div>
    `;

    const result = await window.CivicAPI.compareProposals(idA, idB);
    if (!result) return;

    resultEl.innerHTML = `
      <div class="compare-grid">
        ${proposalCardHtml(result.proposal_a, result.winner_id === result.proposal_a.id)}
        ${proposalCardHtml(result.proposal_b, result.winner_id === result.proposal_b.id)}
      </div>
      <div class="compare-verdict"><strong>AI Verdict:</strong> ${window.CivicUI.escapeHtml(result.comparison_reason)}</div>
    `;
  }

  async function init() {
    if (initialized) return;
    initialized = true;
    allProposals = await window.CivicAPI.getProposals();
    populateSelectors();
    document.getElementById("compareSelectA").addEventListener("change", runCompare);
    document.getElementById("compareSelectB").addEventListener("change", runCompare);
    runCompare();
  }

  document.addEventListener("civic:view-shown", (e) => {
    if (e.detail.name === "compare") init();
  });
})();
