/**
 * analyze.js — Civic Planner AI
 * -------------------------------------------------------------
 * Project-type grid, proposal form submission, loading sequence,
 * and decision report rendering.
 * -------------------------------------------------------------
 */
(function () {
  "use strict";

  const TYPE_ICONS = {
    bus: '<path d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6Z"/><path d="M4 11h16"/><circle cx="7.5" cy="17.5" r="1.5"/><circle cx="16.5" cy="17.5" r="1.5"/>',
    book: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z"/>',
    tree: '<path d="M12 22v-7"/><path d="M9 9a3 3 0 1 1 6 0c0 2-3 4-3 4s-3-2-3-4Z"/><path d="M6 15a3 3 0 1 1 6 0c0 2-3 4-3 4s-3-2-3-4Z"/><path d="M12 15a3 3 0 1 1 6 0c0 2-3 4-3 4s-3-2-3-4Z"/>',
    bolt: '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8Z"/>',
    cross: '<path d="M12 6v12M6 12h12"/><rect x="3" y="3" width="18" height="18" rx="3"/>',
    train: '<rect x="5" y="4" width="14" height="14" rx="7"/><path d="M8 20h8M9 14v0M15 14v0"/>',
  };

  let selectedType = null;

  function renderTypeGrid() {
    const grid = document.getElementById("typeGrid");
    grid.innerHTML = window.CivicAPI.PROJECT_TYPES.map((t) => `
      <button type="button" class="type-option" data-type="${t.id}">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">${TYPE_ICONS[t.icon] || ""}</svg>
        ${t.label}
      </button>
    `).join("");

    grid.querySelectorAll(".type-option").forEach((btn) => {
      btn.addEventListener("click", () => {
        grid.querySelectorAll(".type-option").forEach((b) => b.classList.remove("selected"));
        btn.classList.add("selected");
        selectedType = btn.dataset.type;
        document.getElementById("projectTypeInput").value = selectedType;
      });
    });
  }

  // ---------------------------------------------------------------
  // Loading sequence
  // ---------------------------------------------------------------
  async function runLoadingSequence() {
    const steps = document.querySelectorAll(".loading-step");
    const timings = [400, 900, 1400, 700];
    for (let i = 0; i < steps.length; i++) {
      steps.forEach((s, idx) => {
        s.classList.toggle("active", idx === i);
        s.classList.toggle("done", idx < i);
      });
      await new Promise((r) => setTimeout(r, timings[i]));
    }
    steps.forEach((s) => s.classList.add("done"));
  }

  // ---------------------------------------------------------------
  // Report rendering
  // ---------------------------------------------------------------
  const ASSESSMENT_LABELS = {
    community_benefit: "Community Benefit",
    environmental_impact: "Environmental Impact",
    traffic_impact: "Traffic Impact",
    economic_impact: "Economic Impact",
    cost_effectiveness: "Cost Effectiveness",
  };

  function gaugeSvg(value) {
    const radius = 55;
    const circumference = 2 * Math.PI * radius;
    const offset = circumference - (value / 100) * circumference;
    return `
      <svg viewBox="0 0 130 130">
        <defs>
          <linearGradient id="gaugeGradient" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stop-color="#2563EB" />
            <stop offset="100%" stop-color="#06B6D4" />
          </linearGradient>
        </defs>
        <circle class="gauge-bg" cx="65" cy="65" r="${radius}" />
        <circle class="gauge-fg" cx="65" cy="65" r="${radius}"
          stroke-dasharray="${circumference}" stroke-dashoffset="${offset}" />
      </svg>
    `;
  }

  function scoreBarHtml(label, value) {
    const pct = Math.max(0, Math.min(100, Number(value) || 0));
    return `
      <div class="score-item">
        <div class="score-item-label">${label}</div>
        <div class="score-bar-track"><div class="score-bar-fill" style="width:${pct}%;"></div></div>
        <div class="score-value">${Math.round(pct)} / 100</div>
      </div>
    `;
  }

  function assessmentHtml(label, value) {
    return `
      <div class="score-item">
        <div class="score-item-label">${label}</div>
        <div class="score-value">${window.CivicUI.escapeHtml(String(value || "N/A"))}</div>
      </div>
    `;
  }

  function evidenceItemHtml(facility) {
    return `
      <div class="evidence-item">
        <div class="evidence-item__left">
          <div class="evidence-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">${window.CivicUI.facilityIcon(facility.type)}</svg></div>
          <div>
            <div class="evidence-name">${window.CivicUI.escapeHtml(facility.name)}</div>
            <div class="evidence-type">${facility.type.replace(/_/g, " ")}</div>
          </div>
        </div>
        <div class="evidence-distance">${Math.round(facility.distance_m)}m</div>
      </div>
    `;
  }

  function renderReport(report) {
    const rec = window.CivicUI.recommendationMeta(report.recommendation);
    const riskTone = window.CivicUI.riskTone(report.risk_level);
    const evidence = report.evidenceUsed || report.evidence_used || [];

    const html = `
      <div class="card" style="margin-bottom:20px;">
        <div class="report-header">
          <div>
            <div class="report-address">${window.CivicUI.escapeHtml(report.address)}</div>
            <div class="report-meta">
              <span>${window.CivicUI.projectTypeLabel(report.project_type)}</span>
              <span>·</span>
              <span>${window.CivicUI.formatCurrency(report.budget)}</span>
            </div>
          </div>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            ${window.CivicUI.badgeHtml(rec.label, rec.tone)}
            ${window.CivicUI.badgeHtml(report.risk_level.charAt(0).toUpperCase() + report.risk_level.slice(1) + " Risk", riskTone)}
          </div>
        </div>

        <div class="gauge-wrap">
          <div class="gauge">
            ${gaugeSvg(report.scores.suitability)}
            <div class="gauge-value">
              <div class="num">${report.scores.suitability}</div>
              <div class="label">Suitability</div>
            </div>
          </div>
          <div>
            <div style="font-size:0.82rem; color:var(--ink-soft); margin-bottom:4px;">AI Confidence</div>
            <div class="mono" style="font-size:1.3rem; font-weight:700; color:var(--primary-dark);">${Math.round(report.scores.confidence)}%</div>
            <div style="font-size:0.78rem; color:var(--ink-soft); max-width:220px; margin-top:6px;">Reflects how much reliable nearby context Gemini had to reason with.</div>
          </div>
        </div>

        <div class="score-grid">
          ${scoreBarHtml("Accessibility", report.scores.accessibility)}
          ${Object.keys(ASSESSMENT_LABELS).map((k) => assessmentHtml(ASSESSMENT_LABELS[k], report.scores[k])).join("")}
        </div>

        <div class="report-reason">
          <strong>Why:</strong> ${window.CivicUI.escapeHtml(report.reason)}
        </div>

        ${report.alternative_suggestion ? `
        <div class="alt-suggestion">
          <strong>Alternative:</strong> ${window.CivicUI.escapeHtml(report.alternative_suggestion)}
        </div>` : ""}

        <button class="btn btn-outline btn-sm" id="saveToHistoryBtn">Saved to History</button>
      </div>

      <div class="card">
        <h3 style="font-size:1rem; margin-bottom:16px;">Evidence Used</h3>
        <div class="evidence-list" style="margin-bottom:16px;">
          ${evidence.map((item) => `<div class="evidence-item"><div>${window.CivicUI.escapeHtml(item)}</div></div>`).join("") || '<div class="evidence-item"><div>No OSM evidence cited.</div></div>'}
        </div>
        <h3 style="font-size:1rem; margin-bottom:16px;">Nearby Infrastructure</h3>
        <div class="evidence-list">
          ${report.nearby_facilities.map(evidenceItemHtml).join("") || '<div class="evidence-item"><div>No nearby infrastructure returned.</div></div>'}
        </div>
        <p style="font-size:0.76rem; color:var(--ink-soft); margin-top:14px;">${report.geo_context_note || "Source: OpenStreetMap (Nominatim + Overpass)."}</p>
      </div>
    `;

    const container = document.getElementById("reportContainer");
    container.innerHTML = html;
    container.style.display = "block";

    document.getElementById("saveToHistoryBtn").addEventListener("click", (e) => {
      e.target.textContent = "Saved";
      e.target.disabled = true;
    });
  }

  // ---------------------------------------------------------------
  // Form submission
  // ---------------------------------------------------------------
  async function handleSubmit(e) {
    e.preventDefault();

    const location = window.CivicMap.getSelectedLocation();
    if (!location) {
      alert("Please select a location on the map first.");
      return;
    }
    if (!selectedType) {
      alert("Please choose a project type.");
      return;
    }
    const budget = Number(document.getElementById("budgetInput").value);
    if (!budget || budget <= 0) {
      alert("Please enter a budget greater than zero.");
      return;
    }
    const objective = document.getElementById("objectiveInput").value.trim();

    document.getElementById("resultEmpty").style.display = "none";
    document.getElementById("reportContainer").style.display = "none";
    document.getElementById("loadingPanel").style.display = "flex";
    document.getElementById("analyzeBtn").disabled = true;

    const payload = {
      latitude: location.latitude,
      longitude: location.longitude,
      address: location.address,
      project_type: selectedType,
      budget,
      objective: objective || null,
    };

    try {
      const [report] = await Promise.all([
        window.CivicAPI.analyzeProposal(payload),
        runLoadingSequence(),
      ]);
      renderReport(report);
      document.dispatchEvent(new CustomEvent("civic:data-updated"));
    } catch (err) {
      document.getElementById("resultEmpty").style.display = "block";
      alert(err.message || "Analysis failed. Please try again.");
    } finally {
      document.getElementById("loadingPanel").style.display = "none";
      document.getElementById("analyzeBtn").disabled = false;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    renderTypeGrid();
    document.getElementById("proposalForm").addEventListener("submit", handleSubmit);
  });
})();
