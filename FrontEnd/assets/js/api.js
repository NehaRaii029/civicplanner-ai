/**
 * api.js — Civic Planner AI
 * -------------------------------------------------------------
 * Dummy data + API contract layer.
 * Every function here returns a Promise shaped exactly like the
 * real backend response will be. When the Flask API is ready,
 * only this file needs to change — every other file calls
 * window.CivicAPI.* and doesn't care where the data comes from.
 * -------------------------------------------------------------
 */
(function () {
  "use strict";

  const LATENCY = { short: 350, medium: 900, long: 1600 };

  function delay(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  // ---------------------------------------------------------------
  // Reference data
  // ---------------------------------------------------------------
  const PROJECT_TYPES = [
    { id: "bus_stop", label: "Bus Stop", icon: "bus" },
    { id: "community_library", label: "Community Library", icon: "book" },
    { id: "park", label: "Public Park", icon: "tree" },
    { id: "ev_charging", label: "EV Charging Station", icon: "bolt" },
    { id: "healthcare_center", label: "Healthcare Center", icon: "cross" },
    { id: "metro_station", label: "Metro Station", icon: "train" },
  ];

  const RECOMMENDATION_META = {
    approve: { label: "Approve", tone: "success" },
    approve_with_modification: { label: "Approve with Modification", tone: "info" },
    needs_revision: { label: "Needs Revision", tone: "warning" },
    reject: { label: "Reject", tone: "danger" },
  };

  // ---------------------------------------------------------------
  // Dummy proposals — grounded in real Karnataka geography
  // ---------------------------------------------------------------
  const PROPOSALS = [
    {
      id: 1,
      created_at: "2026-06-18T09:12:00",
      latitude: 12.9352,
      longitude: 77.6146,
      address: "Jayanagar 4th Block, Bengaluru",
      project_type: "community_library",
      budget: 5000000,
      objective: "Serve underserved school-age population",
      scores: {
        accessibility: 8.2, community_benefit: 8.7, environmental_impact: 6.5,
        traffic_impact: 5.0, economic_impact: 7.1, cost_effectiveness: 7.8,
        suitability: 78, confidence: 0.81,
      },
      risk_level: "low",
      recommendation: "approve_with_modification",
      reason: "Two schools sit within 1.2 km and no existing library lies within 3 km, giving this site strong, unmet community demand. Moderate road width near the site may create minor access friction during school pick-up hours.",
      alternative_suggestion: "Shifting the site roughly 400m toward the bus stop cluster would improve transit accessibility for students arriving from outside the immediate neighborhood.",
      nearby_facilities: [
        { type: "school", name: "Govt. Model Higher Primary School", distance_m: 850 },
        { type: "school", name: "St. Theresa's School", distance_m: 1120 },
        { type: "bus_stop", name: "4th Block Bus Stop", distance_m: 300 },
        { type: "park", name: "Jayanagar Park", distance_m: 640 },
      ],
    },
    {
      id: 2,
      created_at: "2026-06-19T14:40:00",
      latitude: 12.2958,
      longitude: 76.6394,
      address: "Vijayanagar 2nd Stage, Mysuru",
      project_type: "ev_charging",
      budget: 1800000,
      objective: "Support growing EV adoption along commuter corridor",
      scores: {
        accessibility: 7.4, community_benefit: 5.9, environmental_impact: 8.3,
        traffic_impact: 6.8, economic_impact: 7.6, cost_effectiveness: 8.1,
        suitability: 74, confidence: 0.76,
      },
      risk_level: "low",
      recommendation: "approve",
      reason: "The site sits directly on a primary arterial road with high daily traffic volume and no existing charging infrastructure within 5 km, positioning it well ahead of rising EV demand along this corridor.",
      alternative_suggestion: null,
      nearby_facilities: [
        { type: "major_road", name: "Hunsur Road (Primary)", distance_m: 40 },
        { type: "bus_stop", name: "Vijayanagar Stop", distance_m: 210 },
        { type: "government_building", name: "Ward Office", distance_m: 980 },
      ],
    },
    {
      id: 3,
      created_at: "2026-06-20T11:05:00",
      latitude: 12.9141,
      longitude: 74.8560,
      address: "Kadri, Mangaluru",
      project_type: "healthcare_center",
      budget: 12500000,
      objective: "Reduce travel distance for primary care in western ward",
      scores: {
        accessibility: 6.1, community_benefit: 9.0, environmental_impact: 6.9,
        traffic_impact: 4.8, economic_impact: 6.4, cost_effectiveness: 6.0,
        suitability: 69, confidence: 0.72,
      },
      risk_level: "medium",
      recommendation: "approve_with_modification",
      reason: "The nearest existing hospital is 4.6 km away, creating a genuine service gap, but the access road is narrow and unsuited to ambulance traffic without widening, raising moderate operational risk.",
      alternative_suggestion: "Pair this proposal with a road-widening request, or evaluate a site 600m north where the road connects directly to the ring road.",
      nearby_facilities: [
        { type: "hospital", name: "Kadri Government Hospital", distance_m: 4600 },
        { type: "school", name: "Kadri High School", distance_m: 500 },
        { type: "bus_stop", name: "Kadri Junction", distance_m: 260 },
      ],
    },
    {
      id: 4,
      created_at: "2026-06-21T08:20:00",
      latitude: 13.3409,
      longitude: 74.7421,
      address: "Malpe Road, Udupi",
      project_type: "park",
      budget: 3200000,
      objective: "Provide green recreation space in a dense residential pocket",
      scores: {
        accessibility: 7.8, community_benefit: 7.2, environmental_impact: 9.1,
        traffic_impact: 3.2, economic_impact: 5.0, cost_effectiveness: 6.9,
        suitability: 75, confidence: 0.79,
      },
      risk_level: "low",
      recommendation: "approve",
      reason: "This residential pocket has no green space within 2 km, and the plot's low traffic exposure makes it well suited to a park without introducing congestion risk.",
      alternative_suggestion: null,
      nearby_facilities: [
        { type: "school", name: "Malpe Primary School", distance_m: 410 },
        { type: "bus_stop", name: "Malpe Beach Road Stop", distance_m: 380 },
      ],
    },
    {
      id: 5,
      created_at: "2026-06-22T16:50:00",
      latitude: 12.9789,
      longitude: 77.6408,
      address: "Indiranagar 100 Feet Road, Bengaluru",
      project_type: "bus_stop",
      budget: 450000,
      objective: "Reduce first/last-mile gap near tech park cluster",
      scores: {
        accessibility: 5.4, community_benefit: 6.0, environmental_impact: 7.0,
        traffic_impact: 8.4, economic_impact: 5.8, cost_effectiveness: 6.2,
        suitability: 52, confidence: 0.68,
      },
      risk_level: "high",
      recommendation: "needs_revision",
      reason: "An existing bus stop already sits 180m away, and the proposed location is on a high-traffic stretch where an additional stop would likely increase congestion without materially improving coverage.",
      alternative_suggestion: "Consider consolidating with the existing stop 180m away and instead adding a stop 900m east, where coverage is currently sparse.",
      nearby_facilities: [
        { type: "bus_stop", name: "100 Feet Road Stop", distance_m: 180 },
        { type: "major_road", name: "100 Feet Road (Secondary)", distance_m: 15 },
      ],
    },
    {
      id: 6,
      created_at: "2026-06-23T10:30:00",
      latitude: 12.9634,
      longitude: 77.5855,
      address: "Basavanagudi, Bengaluru",
      project_type: "metro_station",
      budget: 45000000,
      objective: "Extend transit access to southern heritage district",
      scores: {
        accessibility: 8.9, community_benefit: 8.1, environmental_impact: 5.5,
        traffic_impact: 7.9, economic_impact: 8.8, cost_effectiveness: 5.1,
        suitability: 81, confidence: 0.74,
      },
      risk_level: "medium",
      recommendation: "approve_with_modification",
      reason: "High population density and strong existing commercial activity support strong ridership potential, though construction near heritage structures nearby will require careful phasing to limit disruption.",
      alternative_suggestion: "Recommend a phased construction plan and a heritage-impact review before groundbreaking.",
      nearby_facilities: [
        { type: "government_building", name: "BBMP Ward Office", distance_m: 300 },
        { type: "bus_stop", name: "Bull Temple Road Stop", distance_m: 150 },
        { type: "school", name: "National College", distance_m: 700 },
      ],
    },
    {
      id: 7,
      created_at: "2026-06-24T13:10:00",
      latitude: 15.3647,
      longitude: 75.1240,
      address: "Vidyanagar, Hubballi",
      project_type: "community_library",
      budget: 4200000,
      objective: "Support literacy initiatives in growing suburb",
      scores: {
        accessibility: 6.6, community_benefit: 7.5, environmental_impact: 6.8,
        traffic_impact: 5.5, economic_impact: 6.0, cost_effectiveness: 7.2,
        suitability: 66, confidence: 0.70,
      },
      risk_level: "low",
      recommendation: "approve",
      reason: "The suburb has grown quickly with limited public amenities, and this site sits within walking distance of three residential blocks with no competing facility nearby.",
      alternative_suggestion: null,
      nearby_facilities: [
        { type: "school", name: "Vidyanagar Govt School", distance_m: 600 },
        { type: "park", name: "Vidyanagar Park", distance_m: 900 },
      ],
    },
    {
      id: 8,
      created_at: "2026-06-25T09:45:00",
      latitude: 12.8697,
      longitude: 74.8420,
      address: "Bejai, Mangaluru",
      project_type: "ev_charging",
      budget: 1500000,
      objective: "Pilot charging infrastructure near commercial hub",
      scores: {
        accessibility: 4.8, community_benefit: 4.0, environmental_impact: 7.0,
        traffic_impact: 6.0, economic_impact: 5.2, cost_effectiveness: 4.5,
        suitability: 38, confidence: 0.65,
      },
      risk_level: "high",
      recommendation: "reject",
      reason: "The proposed plot has restricted vehicle access from only one narrow lane, which is unsuitable for the turning radius EV charging bays require, and low nearby footfall does not currently justify the investment.",
      alternative_suggestion: "Evaluate the commercial complex 750m north, which has direct arterial access and higher footfall.",
      nearby_facilities: [
        { type: "major_road", name: "Bejai Church Road (local)", distance_m: 5 },
        { type: "bus_stop", name: "Bejai Stop", distance_m: 420 },
      ],
    },
  ];

  // ---------------------------------------------------------------
  // Dashboard aggregates (precomputed from PROPOSALS, could be
  // recomputed live — kept static here for predictable demo values)
  // ---------------------------------------------------------------
  const DASHBOARD_SUMMARY = {
    total_proposals: 27,
    approved: 12,
    needs_revision: 6,
    rejected: 4,
    approved_with_modification: 5,
    avg_suitability: 68.4,
    avg_risk_label: "Medium-Low",
  };

  const DASHBOARD_CHARTS = {
    by_type: {
      labels: ["Bus Stop", "Library", "Park", "EV Charging", "Healthcare", "Metro"],
      data: [5, 6, 4, 5, 3, 4],
    },
    community_benefit: {
      labels: ["Bus Stop", "Library", "Park", "EV Charging", "Healthcare", "Metro"],
      data: [6.0, 7.9, 7.6, 5.4, 8.6, 7.8],
    },
    environmental_impact: {
      labels: ["Bus Stop", "Library", "Park", "EV Charging", "Healthcare", "Metro"],
      data: [6.8, 6.6, 8.9, 7.6, 6.5, 5.6],
    },
    risk_distribution: {
      labels: ["Low", "Medium", "High"],
      data: [14, 9, 4],
    },
  };

  // ---------------------------------------------------------------
  // Nearby infrastructure generator (used to preview map queries
  // before "analyzing" — mirrors what Overpass will return later)
  // ---------------------------------------------------------------
  function generateNearbyInfra(lat, lng) {
    // Deterministic pseudo-random offsets so the same point always
    // returns the same demo data.
    const seed = Math.abs(Math.round((lat * 1000 + lng * 1000)));
    const rand = (n) => (seed % (n * 97)) / 97;
    return [
      { type: "school", name: "Nearby Government School", distance_m: 400 + rand(9) },
      { type: "bus_stop", name: "Local Bus Stop", distance_m: 150 + rand(5) },
      { type: "park", name: "Neighborhood Park", distance_m: 700 + rand(11) },
      { type: "hospital", name: "Community Health Clinic", distance_m: 1800 + rand(20) },
    ].map((f) => ({ ...f, distance_m: Math.round(f.distance_m) }));
  }

  function generateReport(payload) {
    const infra = generateNearbyInfra(payload.latitude, payload.longitude);
    const nearestSchool = infra.find((f) => f.type === "school");
    const nearestBus = infra.find((f) => f.type === "bus_stop");

    // Lightweight deterministic scoring so demo results feel earned,
    // not random, while remaining clearly synthetic dummy logic.
    const base = 55 + (payload.budget % 30000);
    const suitability = Math.min(92, Math.max(35, Math.round(base % 60) + 30));
    const confidence = Math.round((0.6 + (suitability % 10) / 40) * 100) / 100;

    let recommendation = "needs_revision";
    if (suitability >= 75) recommendation = "approve";
    else if (suitability >= 60) recommendation = "approve_with_modification";
    else if (suitability < 45) recommendation = "reject";

    const riskLevel = suitability >= 70 ? "low" : suitability >= 50 ? "medium" : "high";

    return {
      proposal_id: PROPOSALS.length + 1,
      address: payload.address || "Selected location (address pending)",
      project_type: payload.project_type,
      budget: payload.budget,
      objective: payload.objective || null,
      scores: {
        accessibility: Math.round((6 + (suitability % 7) / 2) * 10) / 10,
        community_benefit: Math.round((6 + (suitability % 5) / 2) * 10) / 10,
        environmental_impact: Math.round((5.5 + (suitability % 6) / 2) * 10) / 10,
        traffic_impact: Math.round((4 + (suitability % 8) / 2) * 10) / 10,
        economic_impact: Math.round((5.5 + (suitability % 4)) * 10) / 10,
        cost_effectiveness: Math.round((5 + (suitability % 9) / 2) * 10) / 10,
        suitability,
        confidence,
      },
      risk_level: riskLevel,
      recommendation,
      reason: `${nearestSchool.name} lies roughly ${nearestSchool.distance_m}m away and ${nearestBus.name} sits ${nearestBus.distance_m}m away, giving this site ${riskLevel === "low" ? "solid" : "mixed"} accessibility for a ${payload.project_type.replace(/_/g, " ")}. ${payload.objective ? `Given the stated objective — "${payload.objective}" — the surrounding context is ${suitability >= 65 ? "generally supportive" : "only partially supportive"}.` : ""}`,
      alternative_suggestion: suitability < 65
        ? "Consider a site closer to the existing transit stop to improve first/last-mile access."
        : null,
      nearby_facilities: infra,
      geo_context_note: "Analysis based on OpenStreetMap-derived context (simulated in this preview build).",
    };
  }

  // ---------------------------------------------------------------
  // Public API — mirrors the future Flask REST contract
  // ---------------------------------------------------------------
  const CivicAPI = {
    PROJECT_TYPES,
    RECOMMENDATION_META,

    async reverseGeocode(lat, lng) {
      await delay(LATENCY.short);
      // Very rough dummy reverse-geocode: snap to nearest known city.
      const cities = [
        { name: "Bengaluru", lat: 12.9716, lng: 77.5946 },
        { name: "Mysuru", lat: 12.2958, lng: 76.6394 },
        { name: "Mangaluru", lat: 12.9141, lng: 74.8560 },
        { name: "Udupi", lat: 13.3409, lng: 74.7421 },
        { name: "Hubballi", lat: 15.3647, lng: 75.1240 },
        { name: "Puttur", lat: 12.7596, lng: 75.2035 },
      ];
      let nearest = cities[0];
      let best = Infinity;
      cities.forEach((c) => {
        const d = Math.hypot(c.lat - lat, c.lng - lng);
        if (d < best) { best = d; nearest = c; }
      });
      return {
        address: `Selected Site, near ${nearest.name}`,
        latitude: lat,
        longitude: lng,
      };
    },

    async getNearbyInfrastructure(lat, lng) {
      await delay(LATENCY.medium);
      return generateNearbyInfra(lat, lng);
    },

    async analyzeProposal(payload) {
      await delay(LATENCY.long);
      return generateReport(payload);
    },

    async getProposals(filters) {
      await delay(LATENCY.medium);
      let results = PROPOSALS.slice();
      if (filters && filters.project_type) {
        results = results.filter((p) => p.project_type === filters.project_type);
      }
      if (filters && filters.recommendation) {
        results = results.filter((p) => p.recommendation === filters.recommendation);
      }
      return results.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
    },

    async getProposal(id) {
      await delay(LATENCY.short);
      return PROPOSALS.find((p) => p.id === Number(id)) || null;
    },

    async getDashboardSummary() {
      await delay(LATENCY.short);
      return DASHBOARD_SUMMARY;
    },

    async getDashboardCharts() {
      await delay(LATENCY.medium);
      return DASHBOARD_CHARTS;
    },

    async compareProposals(idA, idB) {
      await delay(LATENCY.long);
      const a = PROPOSALS.find((p) => p.id === Number(idA));
      const b = PROPOSALS.find((p) => p.id === Number(idB));
      if (!a || !b) return null;
      const winner = a.scores.suitability >= b.scores.suitability ? a : b;
      return {
        proposal_a: a,
        proposal_b: b,
        winner_id: winner.id,
        comparison_reason: `${winner.address} scores higher on suitability (${winner.scores.suitability} vs ${(winner === a ? b : a).scores.suitability}), driven primarily by stronger ${winner.scores.community_benefit > winner.scores.environmental_impact ? "community benefit" : "environmental impact"} and ${winner.risk_level} overall risk.`,
      };
    },

    async assistantQuery(question) {
      await delay(LATENCY.medium);
      const q = question.toLowerCase();

      if (q.includes("rejected")) {
        const rejected = PROPOSALS.filter((p) => p.recommendation === "reject");
        if (rejected.length === 0) return "No proposals in the current history have been rejected.";
        const p = rejected[0];
        return `${p.address} was rejected: ${p.reason}`;
      }
      if (q.includes("highest suitability") || q.includes("best proposal")) {
        const top = PROPOSALS.slice().sort((a, b) => b.scores.suitability - a.scores.suitability)[0];
        return `${top.address} has the highest suitability score at ${top.scores.suitability}/100, for a ${top.project_type.replace(/_/g, " ")} proposal.`;
      }
      if (q.includes("lowest environmental")) {
        const low = PROPOSALS.slice().sort((a, b) => a.scores.environmental_impact - b.scores.environmental_impact)[0];
        return `${low.address} has the lowest environmental impact score at ${low.scores.environmental_impact}/10.`;
      }
      if (q.includes("summarize") && q.includes("approved")) {
        const approved = PROPOSALS.filter((p) => p.recommendation === "approve" || p.recommendation === "approve_with_modification");
        return `There are ${approved.length} approved proposals (including those approved with modification), spanning ${[...new Set(approved.map((p) => p.project_type))].length} project types. Average suitability among them is ${Math.round(approved.reduce((s, p) => s + p.scores.suitability, 0) / approved.length)}/100.`;
      }
      return "Based on the current proposal history, I don't have a direct answer to that yet — try asking about the highest-scoring proposal, a rejected proposal, or a summary of approved proposals.";
    },
  };

  window.CivicAPI = CivicAPI;
})();
