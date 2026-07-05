/**
 * history.js — Civic Planner AI
 * -------------------------------------------------------------
 * Proposal history table: filtering + row-click detail modal.
 * -------------------------------------------------------------
 */
(function () {
  "use strict";

  let initialized = false;

  function populateTypeFilter() {
    const select = document.getElementById("filterType");
    window.CivicAPI.PROJECT_TYPES.forEach((t) => {
      const opt = document.createElement("option");
      opt.value = t.id;
      opt.textContent = t.label;
      select.appendChild(opt);
    });
  }

  async function renderTable() {
    const filters = {
      project_type: document.getElementById("filterType").value,
      recommendation: document.getElementById("filterRec").value,
    };
    const proposals = await window.CivicAPI.getProposals(filters);
    const tbody = document.getElementById("historyTableBody");

    if (proposals.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; color:var(--ink-soft); padding:32px;">No proposals match these filters.</td></tr>`;
      return;
    }

    tbody.innerHTML = proposals.map((p) => {
      const rec = window.CivicUI.recommendationMeta(p.recommendation);
      return `
        <tr data-id="${p.id}">
          <td class="mono" style="font-size:0.8rem;">${window.CivicUI.formatDate(p.created_at)}</td>
          <td>${window.CivicUI.escapeHtml(p.address)}</td>
          <td>${window.CivicUI.projectTypeLabel(p.project_type)}</td>
          <td class="mono">${window.CivicUI.formatCurrency(p.budget)}</td>
          <td class="table-suitability">${p.scores.suitability}</td>
          <td>${window.CivicUI.badgeHtml(rec.label, rec.tone)}</td>
        </tr>
      `;
    }).join("");

    tbody.querySelectorAll("tr[data-id]").forEach((row) => {
      row.addEventListener("click", () => openDetail(Number(row.dataset.id)));
    });
  }

  async function openDetail(id) {
    const p = await window.CivicAPI.getProposal(id);
    if (!p) return;
    const rec = window.CivicUI.recommendationMeta(p.recommendation);

    const html = `
      <div class="report-header">
        <div>
          <div class="report-address">${window.CivicUI.escapeHtml(p.address)}</div>
          <div class="report-meta">
            <span>${window.CivicUI.projectTypeLabel(p.project_type)}</span><span>·</span>
            <span>${window.CivicUI.formatCurrency(p.budget)}</span><span>·</span>
            <span>${window.CivicUI.formatDate(p.created_at)}</span>
          </div>
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          ${window.CivicUI.badgeHtml(rec.label, rec.tone)}
          ${window.CivicUI.badgeHtml(p.risk_level, window.CivicUI.riskTone(p.risk_level))}
        </div>
      </div>

      <div style="display:flex; align-items:center; gap:16px; margin-bottom:20px;">
        <div class="mono" style="font-size:2rem; font-weight:700; color:var(--primary-dark);">${p.scores.suitability}</div>
        <div style="font-size:0.8rem; color:var(--ink-soft);">Suitability score<br/>Confidence: ${Math.round(p.scores.confidence)}%</div>
      </div>

      <div class="score-grid">
        ${["accessibility"]
          .map((k) => `
            <div class="score-item">
              <div class="score-item-label">${k.replace(/_/g, " ")}</div>
              <div class="score-bar-track"><div class="score-bar-fill" style="width:${p.scores[k]}%;"></div></div>
              <div class="score-value">${Math.round(p.scores[k])} / 100</div>
            </div>
          `).join("")}
        ${["community_benefit","environmental_impact","traffic_impact","economic_impact","cost_effectiveness"]
          .map((k) => `
            <div class="score-item">
              <div class="score-item-label">${k.replace(/_/g, " ")}</div>
              <div class="score-value">${window.CivicUI.escapeHtml(String(p.scores[k] || "N/A"))}</div>
            </div>
          `).join("")}
      </div>

      <div class="report-reason"><strong>Why:</strong> ${window.CivicUI.escapeHtml(p.reason)}</div>
      ${p.alternative_suggestion ? `<div class="alt-suggestion"><strong>Alternative:</strong> ${window.CivicUI.escapeHtml(p.alternative_suggestion)}</div>` : ""}

      <h3 style="font-size:0.95rem; margin: 20px 0 12px;">Evidence</h3>
      <div class="evidence-list" style="margin-bottom:12px;">
        ${(p.evidenceUsed || []).map((item) => `<div class="evidence-item"><div>${window.CivicUI.escapeHtml(item)}</div></div>`).join("") || '<div class="evidence-item"><div>No OSM evidence cited.</div></div>'}
      </div>
      <div class="evidence-list">
        ${p.nearby_facilities.map((f) => `
          <div class="evidence-item">
            <div class="evidence-item__left">
              <div class="evidence-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">${window.CivicUI.facilityIcon(f.type)}</svg></div>
              <div>
                <div class="evidence-name">${window.CivicUI.escapeHtml(f.name)}</div>
                <div class="evidence-type">${f.type.replace(/_/g, " ")}</div>
              </div>
            </div>
            <div class="evidence-distance">${Math.round(f.distance_m)}m</div>
          </div>
        `).join("")}
      </div>
    `;
    window.CivicModal.open(html);
  }

  function init() {
    if (initialized) return;
    initialized = true;
    populateTypeFilter();
    renderTable();
    document.getElementById("filterType").addEventListener("change", renderTable);
    document.getElementById("filterRec").addEventListener("change", renderTable);
  }

  document.addEventListener("civic:view-shown", (e) => {
    if (e.detail.name === "history") init();
  });
})();
