/**
 * app.js — Civic Planner AI
 * -------------------------------------------------------------
 * App shell: view routing, nav behavior, modal helpers, and a
 * shared CivicUI utility namespace used by every other module.
 * -------------------------------------------------------------
 */
(function () {
  "use strict";

  // ---------------------------------------------------------------
  // Shared UI utilities
  // ---------------------------------------------------------------
  const FACILITY_ICONS = {
    school: '<path d="M12 3 2 8l10 5 10-5-10-5Z"/><path d="M6 10v6c0 1 2.7 3 6 3s6-2 6-3v-6"/>',
    college: '<path d="M12 3 2 8l10 5 10-5-10-5Z"/><path d="M6 10v6c0 1 2.7 3 6 3s6-2 6-3v-6"/>',
    hospital: '<path d="M12 6v12M6 12h12"/><rect x="3" y="3" width="18" height="18" rx="3"/>',
    park: '<path d="M12 22v-7"/><path d="M9 9a3 3 0 1 1 6 0c0 2-3 4-3 4s-3-2-3-4Z"/><path d="M6 15a3 3 0 1 1 6 0c0 2-3 4-3 4s-3-2-3-4Z"/><path d="M12 15a3 3 0 1 1 6 0c0 2-3 4-3 4s-3-2-3-4Z"/>',
    bus_stop: '<rect x="4" y="6" width="16" height="10" rx="2"/><circle cx="8" cy="18" r="1.5"/><circle cx="16" cy="18" r="1.5"/>',
    metro_station: '<rect x="5" y="4" width="14" height="14" rx="7"/><path d="M8 20h8M9 14v0M15 14v0"/>',
    major_road: '<path d="M4 20 10 4h4l6 16"/><path d="M12 4v16" stroke-dasharray="2 2"/>',
    government_building: '<path d="M3 21h18M5 21V9l7-5 7 5v12"/><path d="M9 21v-6h6v6"/>',
    default: '<circle cx="12" cy="12" r="9"/>',
  };

  function facilityIcon(type) {
    return FACILITY_ICONS[type] || FACILITY_ICONS.default;
  }

  function formatCurrency(amount) {
    if (amount >= 10000000) return `₹${(amount / 10000000).toFixed(2)} Cr`;
    if (amount >= 100000) return `₹${(amount / 100000).toFixed(1)} L`;
    return `₹${amount.toLocaleString("en-IN")}`;
  }

  function formatDate(iso) {
    const d = new Date(iso);
    return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
  }

  function projectTypeLabel(id) {
    const found = (window.CivicAPI.PROJECT_TYPES || []).find((t) => t.id === id);
    return found ? found.label : id.replace(/_/g, " ");
  }

  function recommendationMeta(rec) {
    return window.CivicAPI.RECOMMENDATION_META[rec] || { label: rec, tone: "info" };
  }

  function riskTone(risk) {
    const normalized = String(risk || "").toLowerCase();
    if (normalized === "low") return "success";
    if (normalized === "medium") return "warning";
    return "danger";
  }

  function badgeHtml(label, tone) {
    return `<span class="badge badge-${tone}"><span class="badge-dot"></span>${label}</span>`;
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  window.CivicUI = {
    facilityIcon,
    formatCurrency,
    formatDate,
    projectTypeLabel,
    recommendationMeta,
    riskTone,
    badgeHtml,
    escapeHtml,
  };

  // ---------------------------------------------------------------
  // View routing
  // ---------------------------------------------------------------
  const views = document.querySelectorAll(".view");
  const navLinks = document.querySelectorAll(".nav-link");

  function showView(name) {
    views.forEach((v) => v.classList.toggle("active", v.id === `view-${name}`));
    navLinks.forEach((l) => l.classList.toggle("active", l.dataset.view === name));
    window.scrollTo({ top: 0, behavior: "smooth" });
    document.getElementById("navLinks").classList.remove("open");

    // Lazy-init views the first time they're shown so charts/maps
    // that need visible containers render with correct dimensions.
    document.dispatchEvent(new CustomEvent("civic:view-shown", { detail: { name } }));
  }

  navLinks.forEach((link) => {
    link.addEventListener("click", (e) => {
      e.preventDefault();
      showView(link.dataset.view);
    });
  });

  document.querySelectorAll("[data-nav]").forEach((btn) => {
    btn.addEventListener("click", () => showView(btn.dataset.nav));
  });

  document.getElementById("navToggle").addEventListener("click", () => {
    document.getElementById("navLinks").classList.toggle("open");
  });

  window.CivicNav = { showView };

  // ---------------------------------------------------------------
  // Generic modal helpers
  // ---------------------------------------------------------------
  const detailModal = document.getElementById("detailModal");
  const detailModalBody = document.getElementById("detailModalBody");

  function openModal(html) {
    detailModalBody.innerHTML = html;
    detailModal.classList.add("open");
  }

  function closeModal() {
    detailModal.classList.remove("open");
  }

  document.getElementById("detailModalClose").addEventListener("click", closeModal);
  detailModal.addEventListener("click", (e) => {
    if (e.target === detailModal) closeModal();
  });

  window.CivicModal = { open: openModal, close: closeModal };
})();
