/**
 * map.js — Civic Planner AI
 * -------------------------------------------------------------
 * Leaflet map init + click-to-select-site behavior.
 * -------------------------------------------------------------
 */
(function () {
  "use strict";

  let map, marker;
  let selectedLocation = null;

  function init() {
    // Centered on Karnataka so the default view matches the demo data
    map = L.map("map", { zoomControl: true }).setView([13.5, 76.0], 7);

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);

    // Preload a couple of subtle markers so the map doesn't look empty
    // before the planner has clicked anywhere.
    const seedPoints = [
      { lat: 12.9716, lng: 77.5946, label: "Bengaluru" },
      { lat: 12.2958, lng: 76.6394, label: "Mysuru" },
      { lat: 12.9141, lng: 74.8560, label: "Mangaluru" },
    ];
    seedPoints.forEach((p) => {
      L.circleMarker([p.lat, p.lng], {
        radius: 5,
        color: "#2563EB",
        fillColor: "#06B6D4",
        fillOpacity: 0.6,
        weight: 1,
      }).addTo(map).bindTooltip(p.label, { direction: "top" });
    });

    map.on("click", onMapClick);
  }

  async function onMapClick(e) {
    const { lat, lng } = e.latlng;
    selectedLocation = { latitude: lat, longitude: lng };

    if (marker) map.removeLayer(marker);
    marker = L.marker([lat, lng], {
      icon: L.divIcon({
        className: "",
        html: `<div style="width:18px;height:18px;border-radius:50%;background:#2563EB;border:3px solid white;box-shadow:0 2px 8px rgba(37,99,235,0.5);"></div>`,
        iconSize: [18, 18],
        iconAnchor: [9, 9],
      }),
    }).addTo(map);

    document.getElementById("latInput").value = lat.toFixed(5);
    document.getElementById("lngInput").value = lng.toFixed(5);

    const addressPreview = document.getElementById("addressPreview");
    addressPreview.textContent = "Resolving address…";

    const geo = await window.CivicAPI.reverseGeocode(lat, lng);
    addressPreview.textContent = geo.address;
    selectedLocation.address = geo.address;

    document.dispatchEvent(new CustomEvent("civic:location-selected", { detail: selectedLocation }));
  }

  function getSelectedLocation() {
    return selectedLocation;
  }

  document.addEventListener("DOMContentLoaded", init);

  window.CivicMap = { getSelectedLocation };
})();
