/**
 * api.js - Civic Planner AI
 * -------------------------------------------------------------
 * Real REST API contract layer. All UI modules call CivicAPI;
 * this file is the only place that knows backend endpoint details.
 * -------------------------------------------------------------
 */
(function () {
  "use strict";

  const API_BASE_URL =
    window.CIVIC_API_BASE_URL || "https://civicplanner-ai.onrender.com";

  const PROJECT_TYPES = [
    { id: "bus_stop", label: "Bus Stop", icon: "bus" },
    { id: "community_library", label: "Community Library", icon: "book" },
    { id: "park", label: "Public Park", icon: "tree" },
    { id: "ev_charging", label: "EV Charging Station", icon: "bolt" },
    { id: "healthcare_center", label: "Healthcare Center", icon: "cross" },
    { id: "metro_station", label: "Metro Station", icon: "train" },
  ];

  const RECOMMENDATION_META = {
    "Highly Recommended": { label: "Highly Recommended", tone: "success" },
    Recommended: { label: "Recommended", tone: "info" },
    "Needs Further Study": { label: "Needs Further Study", tone: "warning" },
    "Not Recommended": { label: "Not Recommended", tone: "danger" },
  };

  async function request(path, options) {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.message || data.error || `Request failed: ${response.status}`);
    }
    return data;
  }

  function normalizeProposal(raw) {
    const ai = raw.aiReport || raw.ai_report || {};
    const scores = raw.scores || {};
    const geo = raw.geoContext || raw.geo_context || {};
    const suitability = Number(ai.suitabilityScore ?? scores.suitability ?? 0);
    const accessibility = Number(ai.accessibilityScore ?? scores.accessibility ?? 0);
    const confidenceRaw = Number(ai.confidenceScore ?? scores.confidence ?? 0);
    const confidence = confidenceRaw <= 1 ? confidenceRaw * 100 : confidenceRaw;
    const evidence = raw.evidenceUsed || raw.evidence_used || ai.evidenceUsed || [];

    return {
      ...raw,
      id: raw.id || raw.proposal_id,
      address: raw.address || geo.address || "Selected location",
      project_type: raw.project_type || raw.projectType,
      aiReport: ai,
      ai_report: ai,
      scores: {
        suitability,
        accessibility,
        confidence,
        community_benefit: ai.communityBenefit ?? scores.community_benefit ?? "",
        environmental_impact: ai.environmentalImpact ?? scores.environmental_impact ?? "",
        traffic_impact: ai.trafficImpact ?? scores.traffic_impact ?? "",
        economic_impact: ai.economicImpact ?? scores.economic_impact ?? "",
        cost_effectiveness: ai.costEffectiveness ?? scores.cost_effectiveness ?? "",
      },
      risk_level: ai.riskLevel || raw.riskLevel || raw.risk_level || "",
      recommendation: ai.recommendation || raw.recommendation || "",
      reason: ai.reason || raw.reason || "",
      evidenceUsed: evidence,
      evidence_used: evidence,
      alternative_suggestion: ai.alternativeSuggestion || raw.alternativeSuggestion || raw.alternative_suggestion || "",
      nearby_facilities: raw.nearby_facilities || [],
      geo_context: geo,
    };
  }

  function queryString(filters) {
    const params = new URLSearchParams();
    if (filters && filters.project_type) params.set("project_type", filters.project_type);
    if (filters && filters.recommendation) params.set("recommendation", filters.recommendation);
    const qs = params.toString();
    return qs ? `?${qs}` : "";
  }

  const CivicAPI = {
    PROJECT_TYPES,
    RECOMMENDATION_META,

    async reverseGeocode(lat, lng) {
      return request(`/api/geocode/reverse?lat=${encodeURIComponent(lat)}&lng=${encodeURIComponent(lng)}`);
    },

    async getNearbyInfrastructure() {
      return [];
    },

    async analyzeProposal(payload) {
      const body = {
        latitude: payload.latitude,
        longitude: payload.longitude,
        projectType: payload.project_type || payload.projectType,
        budget: payload.budget,
        objective: payload.objective || null,
      };
      return normalizeProposal(await request("/api/proposals/analyze", {
        method: "POST",
        body: JSON.stringify(body),
      }));
    },

    async getProposals(filters) {
      const proposals = await request(`/api/proposals${queryString(filters)}`);
      return proposals.map(normalizeProposal);
    },

    async getProposal(id) {
      return normalizeProposal(await request(`/api/proposals/${id}`));
    },

    async getDashboardSummary() {
      return request("/api/dashboard/summary");
    },

    async getDashboardCharts() {
      return request("/api/dashboard/charts");
    },

    async compareProposals(idA, idB) {
      const [a, b] = await Promise.all([this.getProposal(idA), this.getProposal(idB)]);
      if (!a || !b) return null;
      const winner = a.scores.suitability >= b.scores.suitability ? a : b;
      const other = winner.id === a.id ? b : a;
      return {
        proposal_a: a,
        proposal_b: b,
        winner_id: winner.id,
        comparison_reason: `${winner.address} has the stronger suitability score (${winner.scores.suitability} vs ${other.scores.suitability}) based on the stored Gemini decision reports and OSM evidence.`,
      };
    },

    async assistantQuery(question) {
      const proposals = await this.getProposals();
      if (proposals.length === 0) return "No analyzed proposals are stored yet.";
      const q = question.toLowerCase();
      if (q.includes("highest suitability") || q.includes("best proposal")) {
        const top = proposals.slice().sort((a, b) => b.scores.suitability - a.scores.suitability)[0];
        return `${top.address} has the highest suitability score at ${top.scores.suitability}/100 for ${top.recommendation}.`;
      }
      if (q.includes("rejected") || q.includes("not recommended")) {
        const rejected = proposals.filter((p) => p.recommendation === "Not Recommended");
        return rejected.length
          ? `${rejected[0].address} was Not Recommended: ${rejected[0].reason}`
          : "No stored proposals are currently marked Not Recommended.";
      }
      if (q.includes("approved") || q.includes("recommended")) {
        const recommended = proposals.filter((p) => p.recommendation === "Highly Recommended" || p.recommendation === "Recommended");
        return `${recommended.length} stored proposals are Recommended or Highly Recommended.`;
      }
      return "I can answer from stored proposal reports. Try asking about highest suitability, recommended proposals, or Not Recommended proposals.";
    },
  };

  window.CivicAPI = CivicAPI;
})();
