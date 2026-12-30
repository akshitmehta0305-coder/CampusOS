import { html } from "./Charts.js";
const { useEffect, useRef } = window.React;

export function CampusMap({
  mapData,
  layers,
  searchQuery = "",
  filterType = "all",
  onSelectEntity,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerGroupRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || !window.L || mapRef.current) return;
    const center = mapData?.campus
      ? [mapData.campus.center_lat, mapData.campus.center_lng]
      : [28.4744, 77.4840];
    const map = window.L.map(containerRef.current, {
      center,
      zoom: mapData?.campus?.zoom_level || 16,
      zoomControl: true,
    });

    window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    layerGroupRef.current = window.L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group || !mapData) return;

    if (mapData.campus) {
      map.setView([mapData.campus.center_lat, mapData.campus.center_lng], mapData.campus.zoom_level || 16);
    }
    group.clearLayers();
    const q = searchQuery.trim().toLowerCase();

    // 1. Campus Boundary
    if (layers.boundary) {
      for (const b of mapData.boundaries || []) {
        if (b.polygon_geojson?.coordinates) {
          window.L.geoJSON(b.polygon_geojson, {
            style: {
              color: "#1c1e21",
              weight: 2,
              dashArray: "6 5",
              fillColor: "#fc8019",
              fillOpacity: 0.04,
            },
          })
            .bindTooltip(`${b.name} (${b.source_label})`)
            .addTo(group);
        }
      }
    }

    // 2. Zones + Demand Hotspots
    if (layers.zones || layers.hotspots) {
      for (const z of mapData.zones || []) {
        if (q && !z.name.toLowerCase().includes(q) && !z.code.toLowerCase().includes(q)) continue;
        const intensity = z.hotspot_intensity || 0.3;
        const fill = layers.hotspots
          ? intensity >= 0.75
            ? "#dc2626"
            : intensity >= 0.5
            ? "#f59e0b"
            : "#16a34a"
          : "#3b82f6";

        if (z.polygon_geojson?.coordinates) {
          const poly = window.L.geoJSON(z.polygon_geojson, {
            style: {
              color: fill,
              weight: 1.5,
              fillColor: fill,
              fillOpacity: layers.hotspots ? 0.25 : 0.1,
            },
          });
          poly.on("click", () => onSelectEntity?.({ kind: "zone", data: z }));
          poly.bindTooltip(`${z.name} · Demand ~${z.estimated_demand_units}/hr`);
          poly.addTo(group);
        }
      }
    }

    // 3. Delivery Coverage Zones
    if (layers.coverage) {
      for (const rst of mapData.restaurants || []) {
        if (rst.coverage_geojson?.coordinates) {
          window.L.geoJSON(rst.coverage_geojson, {
            style: {
              color: "#fc8019",
              weight: 1,
              dashArray: "3 4",
              fillColor: "#fc8019",
              fillOpacity: 0.05,
            },
          })
            .bindTooltip(`${rst.name} coverage (${rst.delivery_radius_m}m)`)
            .addTo(group);
        }
      }
    }

    // 4. Buildings & Hostels
    if (layers.buildings && (filterType === "all" || filterType === "building")) {
      for (const b of mapData.buildings || []) {
        if (q && !b.name.toLowerCase().includes(q) && !b.building_type.toLowerCase().includes(q)) continue;
        const color = b.building_type === "hostel" ? "#7c3aed" : b.building_type === "mess" ? "#0d9488" : "#2563eb";
        const marker = window.L.circleMarker([b.lat, b.lng], {
          radius: 7,
          color: "#ffffff",
          weight: 2,
          fillColor: color,
          fillOpacity: 0.92,
        });
        marker.on("click", () => onSelectEntity?.({ kind: "building", data: b }));
        marker.bindTooltip(`${b.name} (${b.building_type})`);
        marker.addTo(group);
      }
    }

    // 5. Gates & Access Restrictions
    if (layers.gates && (filterType === "all" || filterType === "gate")) {
      for (const g of mapData.gates || []) {
        if (q && !g.name.toLowerCase().includes(q) && !g.gate_code.toLowerCase().includes(q)) continue;
        const gColor =
          g.accessibility_status === "open"
            ? "#16a34a"
            : g.accessibility_status === "restricted" || g.accessibility_status === "closed"
            ? "#dc2626"
            : "#d97706";
        const marker = window.L.circleMarker([g.lat, g.lng], {
          radius: 8,
          color: "#111827",
          weight: 2,
          fillColor: gColor,
          fillOpacity: 0.95,
        });
        marker.on("click", () => onSelectEntity?.({ kind: "gate", data: g }));
        marker.bindTooltip(`Gate ${g.gate_code}: ${g.name} [${g.accessibility_status}]`);
        marker.addTo(group);
      }
    }

    // 6. Restaurants & Food Outlets
    if (layers.restaurants && (filterType === "all" || filterType === "restaurant")) {
      for (const rst of mapData.restaurants || []) {
        if (
          q &&
          !rst.name.toLowerCase().includes(q) &&
          !rst.cuisine_summary.toLowerCase().includes(q)
        ) {
          continue;
        }
        const rColor =
          rst.operating_status === "open"
            ? "#fc8019"
            : rst.operating_status === "busy"
            ? "#d97706"
            : "#6b7280";
        const marker = window.L.circleMarker([rst.lat, rst.lng], {
          radius: 9,
          color: "#ffffff",
          weight: 2.5,
          fillColor: rColor,
          fillOpacity: 1,
        });
        marker.on("click", () => onSelectEntity?.({ kind: "restaurant", data: rst }));
        marker.bindTooltip(`${rst.name} (${rst.operating_status} · ${rst.avg_prep_minutes}m prep)`);
        marker.addTo(group);
      }
    }
  }, [mapData, JSON.stringify(layers), searchQuery, filterType]);

  return html`<div class="map-canvas" ref=${containerRef} aria-label="Interactive Campus Twin Map"></div>`;
}
