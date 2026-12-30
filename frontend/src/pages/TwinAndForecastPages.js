import { apiFetch } from "../api.js";
import { CampusMap } from "../components/CampusMap.js";
import { ChartCanvas, DemoBadge, StatusBadge, html } from "../components/Charts.js";
const { useState } = window.React;

export function CampusTwinPage({ mapData, activeCampusId, onRefreshMap, user }) {
  const [layers, setLayers] = useState({
    boundary: true,
    zones: true,
    hotspots: true,
    buildings: true,
    gates: true,
    restaurants: true,
    coverage: false,
  });
  const [searchQuery, setSearchQuery] = useState("");
  const [filterType, setFilterType] = useState("all");
  const [selected, setSelected] = useState(null);
  const [corrOpen, setCorrOpen] = useState(false);
  const [corrTitle, setCorrTitle] = useState("");
  const [corrDesc, setCorrDesc] = useState("");
  const [corrMsg, setCorrMsg] = useState("");

  function toggleLayer(key) {
    setLayers((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  async function submitCorrection(e) {
    e.preventDefault();
    setCorrMsg("");
    try {
      await apiFetch("/api/v1/reports", {
        method: "POST",
        body: {
          campus_id: activeCampusId,
          zone_id: selected?.kind === "zone" ? selected.data.id : selected?.data?.zone_id || null,
          restaurant_id: selected?.kind === "restaurant" ? selected.data.id : null,
          report_type: "campus_correction",
          title: corrTitle,
          description: corrDesc,
          reported_status: "correction_requested",
          ttl_hours: 48,
        },
      });
      setCorrMsg("Correction submitted to Campus Admin verification queue.");
      setCorrTitle("");
      setCorrDesc("");
      setCorrOpen(false);
      await onRefreshMap();
    } catch (err) {
      setCorrMsg(err.message);
    }
  }

  const layerLabels = [
    ["boundary", "Boundary"],
    ["zones", "Campus Zones"],
    ["hotspots", "Demand Hotspots"],
    ["buildings", "Buildings & Hostels"],
    ["gates", "Gates & Access"],
    ["restaurants", "Food Outlets"],
    ["coverage", "Delivery Coverage"],
  ];

  return html`
    <div class="stack-md">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Interactive Campus Twin — ${mapData?.campus?.short_name || "Campus Map"}</h2>
            <p class="card-subtitle">${mapData?.data_disclaimer}</p>
          </div>
          <${DemoBadge} text="SAMPLE GEOSPATIAL TWIN" />
        </div>

        <div style=${{ display: "flex", gap: "10px", flexWrap: "wrap", marginBottom: "12px" }}>
          <input
            style=${{ flex: "1 1 240px", padding: "8px 10px", borderRadius: "8px", border: "1px solid var(--border-strong)" }}
            placeholder="Search buildings, hostels, gates, zones, or outlets..."
            value=${searchQuery}
            onInput=${(e) => setSearchQuery(e.target.value)}
          />
          <select
            style=${{ padding: "8px 10px", borderRadius: "8px", border: "1px solid var(--border-strong)" }}
            value=${filterType}
            onChange=${(e) => setFilterType(e.target.value)}
          >
            <option value="all">All Map Markers</option>
            <option value="restaurant">Food Outlets Only</option>
            <option value="building">Buildings & Hostels</option>
            <option value="gate">Gates & Entry Points</option>
          </select>
          <button class="btn btn-secondary btn-sm" onClick=${() => setCorrOpen(!corrOpen)}>
            Submit Campus Correction
          </button>
        </div>

        <div class="layer-toggles">
          ${layerLabels.map(
            ([k, label]) => html`
              <button key=${k} class="layer-chip ${layers[k] ? "on" : ""}" onClick=${() => toggleLayer(k)}>
                ${layers[k] ? "✓" : "+"} ${label}
              </button>
            `
          )}
        </div>

        ${corrMsg && html`<div class="alert-banner info">${corrMsg}</div>`}

        ${corrOpen &&
        html`
          <form class="card" style=${{ marginBottom: "14px", background: "var(--bg-subtle)" }} onSubmit=${submitCorrection}>
            <h4 style=${{ margin: "0 0 8px" }}>Submit Campus Information Correction</h4>
            ${!user && html`<p class="card-subtitle">Sign in first to submit verified corrections.</p>`}
            <div class="form-grid">
              <div class="field">
                <label>Correction Summary</label>
                <input required minlength="4" value=${corrTitle} onInput=${(e) => setCorrTitle(e.target.value)} placeholder="e.g. Gate 2 evening closing time changed to 21:00" />
              </div>
              <div class="field">
                <label>Details & Verification Context</label>
                <textarea required minlength="8" rows="2" value=${corrDesc} onInput=${(e) => setCorrDesc(e.target.value)} placeholder="Describe the updated location, hours, or access rule..."></textarea>
              </div>
              <div style=${{ display: "flex", gap: "8px" }}>
                <button class="btn btn-primary btn-sm" type="submit">Submit Correction</button>
                <button class="btn btn-secondary btn-sm" type="button" onClick=${() => setCorrOpen(false)}>Cancel</button>
              </div>
            </div>
          </form>
        `}

        <div class="twin-layout">
          <${CampusMap}
            mapData=${mapData}
            layers=${layers}
            searchQuery=${searchQuery}
            filterType=${filterType}
            onSelectEntity=${setSelected}
          />

          <div class="card" style=${{ height: "520px", overflowY: "auto" }}>
            <h3 class="card-title">Spatial Inspector</h3>
            <p class="card-subtitle" style=${{ marginBottom: "12px" }}>
              Click any zone, building, gate, or food outlet on the map.
            </p>
            ${!selected
              ? html`
                  <div class="stack-sm">
                    <div class="alert-banner info">
                      Showing ${(mapData?.zones || []).length} zones, ${(mapData?.buildings || []).length} buildings,
                      ${(mapData?.gates || []).length} gates, and ${(mapData?.restaurants || []).length} outlets.
                    </div>
                    <strong>Active Access Restrictions</strong>
                    ${(mapData?.access_rules || []).map(
                      (r) => html`
                        <div key=${r.id} style=${{ padding: "8px", border: "1px solid var(--border-subtle)", borderRadius: "8px" }}>
                          <div style=${{ display: "flex", justifyContent: "space-between" }}>
                            <strong>${r.title}</strong>
                            <${StatusBadge} status=${r.severity === "high" ? "critical" : "warning"} label=${r.severity} />
                          </div>
                          <div style=${{ fontSize: "12px", color: "var(--text-muted)", marginTop: "4px" }}>${r.description}</div>
                        </div>
                      `
                    )}
                  </div>
                `
              : html`
                  <div class="stack-sm">
                    <div style=${{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <span class="badge badge-info">${selected.kind.toUpperCase()}</span>
                      <button class="btn btn-secondary btn-sm" onClick=${() => setSelected(null)}>Clear</button>
                    </div>
                    <h4 style=${{ margin: "6px 0" }}>${selected.data.name}</h4>
                    ${selected.kind === "restaurant" &&
                    html`
                      <div class="stack-sm">
                        <div>Status: <${StatusBadge} status=${selected.data.operating_status} /></div>
                        <div>Verification: <${StatusBadge} status=${selected.data.verification_status} /></div>
                        <div>Cuisine: ${selected.data.cuisine_summary}</div>
                        <div>Avg Prep: <strong>${selected.data.avg_prep_minutes} min</strong></div>
                        <div>Coverage Radius: ${selected.data.delivery_radius_m}m</div>
                        ${selected.data.capacity &&
                        html`
                          <div style=${{ padding: "8px", background: "var(--bg-subtle)", borderRadius: "8px" }}>
                            <strong>Capacity</strong>: ${selected.data.capacity.active_orders_per_hour} /
                            ${selected.data.capacity.max_orders_per_hour} orders/hr (${selected.data.capacity.kitchen_load_pct}% load)
                          </div>
                        `}
                      </div>
                    `}
                    ${selected.kind === "zone" &&
                    html`
                      <div class="stack-sm">
                        <div>Type: <strong>${selected.data.zone_type}</strong></div>
                        <div>Active Pop Estimate: ${selected.data.active_population_estimate}</div>
                        <div>Est. Demand: <strong>${selected.data.estimated_demand_units} orders/hr</strong></div>
                        <div>Available Capacity: <strong>${selected.data.available_capacity_units} orders/hr</strong></div>
                        <div>Hotspot Intensity: <strong>${Math.round(selected.data.hotspot_intensity * 100)}%</strong></div>
                      </div>
                    `}
                    ${selected.kind === "building" &&
                    html`
                      <div class="stack-sm">
                        <div>Type: <strong>${selected.data.building_type}</strong> · Floors: ${selected.data.floors}</div>
                        <div>Est. Capacity: ${selected.data.capacity_estimate}</div>
                        <div>Notes: ${selected.data.access_notes || "None"}</div>
                      </div>
                    `}
                    ${selected.kind === "gate" &&
                    html`
                      <div class="stack-sm">
                        <div>Accessibility: <${StatusBadge} status=${selected.data.accessibility_status} /></div>
                        <div>Vehicles Allowed: ${selected.data.vehicle_allowed ? "Yes" : "Restricted"}</div>
                        <div>Delivery Handover: ${selected.data.delivery_handover_allowed ? "Allowed" : "Blocked"}</div>
                        <div>Schedule: ${selected.data.operating_hours_note}</div>
                      </div>
                    `}
                  </div>
                `}
          </div>
        </div>
      </div>
    </div>
  `;
}

export function DemandHeatmapPage({ forecastData, scenario, onChangeScenario }) {
  const heatmap = forecastData?.heatmap || [];
  const chartData = {
    labels: heatmap.map((z) => z.zone_code),
    datasets: [
      {
        label: "Peak Predicted Demand (orders/hr)",
        data: heatmap.map((z) => z.peak_demand_units),
        backgroundColor: "#fc8019",
      },
      {
        label: "Available Kitchen Capacity (orders/hr)",
        data: heatmap.map((z) => z.available_capacity_units),
        backgroundColor: "#1c1e21",
      },
    ],
  };

  return html`
    <div class="stack-md">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Campus Demand Heatmap & Zone Comparison</h2>
            <p class="card-subtitle">Spatial demand intensity vs active outlet preparation capacity</p>
          </div>
          <div style=${{ display: "flex", gap: "8px", alignItems: "center" }}>
            <${DemoBadge} text="SIMULATED HEATMAP" />
            <select value=${scenario} onChange=${(e) => onChangeScenario(e.target.value)} style=${{ padding: "6px 10px", borderRadius: "8px" }}>
              <option value="baseline">Baseline</option>
              <option value="normal_weekday">Normal Weekday</option>
              <option value="exam_week">Examination Week</option>
              <option value="festival_day">Festival Day</option>
              <option value="late_night_study">Late-Night Study</option>
              <option value="high_attendance_event">High-Attendance Event</option>
            </select>
          </div>
        </div>

        <div class="grid-3" style=${{ marginBottom: "16px" }}>
          ${heatmap.map(
            (z) => html`
              <div key=${z.zone_id} class="kpi-card">
                <div style=${{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <strong>${z.zone_name}</strong>
                  <${StatusBadge}
                    status=${z.peak_supply_gap > 10 ? "critical" : z.peak_supply_gap > 0 ? "warning" : "verified"}
                    label=${z.peak_supply_gap > 0 ? `Gap +${z.peak_supply_gap}` : "Balanced"}
                  />
                </div>
                <div class="kpi-value">${Math.round(z.intensity * 100)}% intensity</div>
                <div class="kpi-meta">
                  Peak ${z.peak_demand_units}/hr at ${String(z.peak_hour).padStart(2, "0")}:00 vs
                  ${z.available_capacity_units}/hr supply
                </div>
              </div>
            `
          )}
        </div>

        <${ChartCanvas} type="bar" data=${chartData} height=${280} />
      </div>
    </div>
  `;
}

export function HungerForecastPage({
  activeCampusId,
  forecastData,
  insightsData,
  scenario,
  horizon,
  onChangeScenario,
  onChangeHorizon,
  onReloadForecasts,
}) {
  const [generating, setGenerating] = useState(false);
  const [msg, setMsg] = useState("");

  async function recompute() {
    setGenerating(true);
    setMsg("");
    try {
      await apiFetch("/api/v1/demand/forecasts/generate", {
        method: "POST",
        body: { campus_id: activeCampusId, scenario, horizon_type: horizon },
      });
      await onReloadForecasts(scenario, horizon);
      setMsg("Forecasts recomputed and persisted.");
    } catch (err) {
      setMsg(err.message);
    } finally {
      setGenerating(false);
    }
  }

  const forecasts = forecastData?.forecasts || [];
  // Aggregate across zones by forecast_for timestamp
  const bucketMap = new Map();
  for (const f of forecasts) {
    const k = f.forecast_for;
    const entry = bucketMap.get(k) || { label: k, demand: 0, cap: 0 };
    entry.demand += f.predicted_demand_units;
    entry.cap += f.available_capacity_units;
    bucketMap.set(k, entry);
  }
  const timeSeries = Array.from(bucketMap.values()).slice(0, 24);

  const lineData = {
    labels: timeSeries.map((t) => {
      const d = new Date(t.label);
      return horizon === "hourly" ? `${String(d.getHours()).padStart(2, "0")}:00` : d.toLocaleDateString();
    }),
    datasets: [
      {
        label: "Predicted Campus Demand",
        data: timeSeries.map((t) => Math.round(t.demand * 10) / 10),
        borderColor: "#fc8019",
        backgroundColor: "rgba(252,128,25,0.14)",
        fill: true,
        tension: 0.3,
      },
      {
        label: "Active Kitchen Capacity",
        data: timeSeries.map((t) => Math.round(t.cap * 10) / 10),
        borderColor: "#15803d",
        borderDash: [5, 4],
        tension: 0.2,
      },
    ],
  };

  const avp = forecastData?.actual_vs_predicted || [];
  const avpData = {
    labels: avp.map((x) => `${String(x.hour_bucket).padStart(2, "0")}:00`),
    datasets: [
      { label: "Observed Demand", data: avp.map((x) => x.actual_demand), borderColor: "#1c1e21", tension: 0.25 },
      { label: "Predicted Baseline", data: avp.map((x) => x.predicted_demand), borderColor: "#2563eb", borderDash: [4, 4], tension: 0.25 },
    ],
  };

  const cats = forecastData?.category_breakdown || [];
  const catChart = {
    labels: cats.map((c) => c.category_name),
    datasets: [
      {
        label: "Projected Category Demand",
        data: cats.map((c) => c.predicted_demand_units),
        backgroundColor: ["#fc8019", "#f59e0b", "#15803d", "#2563eb", "#7c3aed", "#64748b"],
      },
    ],
  };

  const ev = forecastData?.evaluation;
  const summary = forecastData?.model_summary;

  return html`
    <div class="stack-md">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Hunger Forecast Engine</h2>
            <p class="card-subtitle">
              Model: <strong>${summary?.model_name || "baseline"}</strong> · Freshness:
              <strong>${summary?.data_freshness_minutes ?? "--"} min</strong> ·
              ${summary?.limitations}
            </p>
          </div>
          <div style=${{ display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center" }}>
            <${DemoBadge} text="SIMULATED + BASELINE MODEL" />
            <select value=${scenario} onChange=${(e) => onChangeScenario(e.target.value)} style=${{ padding: "6px 8px", borderRadius: "8px" }}>
              <option value="baseline">Baseline</option>
              <option value="normal_weekday">Normal Weekday</option>
              <option value="exam_week">Examination Week</option>
              <option value="festival_day">Festival Day</option>
              <option value="late_night_study">Late-Night Study</option>
              <option value="high_attendance_event">High-Attendance Event</option>
            </select>
            <select value=${horizon} onChange=${(e) => onChangeHorizon(e.target.value)} style=${{ padding: "6px 8px", borderRadius: "8px" }}>
              <option value="hourly">Hourly (24h)</option>
              <option value="daily">Daily (7d)</option>
              <option value="weekly">Weekly (4w)</option>
            </select>
            <button class="btn btn-primary btn-sm" onClick=${recompute} disabled=${generating}>
              ${generating ? "Running..." : "Recompute Forecast"}
            </button>
          </div>
        </div>

        ${msg && html`<div class="alert-banner success">${msg}</div>`}

        <div class="grid-4" style=${{ marginBottom: "16px" }}>
          <div class="kpi-card">
            <div class="kpi-label">Holdout MAE</div>
            <div class="kpi-value">${ev ? ev.mae : "--"}</div>
            <div class="kpi-meta">Orders/hr absolute error (${ev?.sample_count || 0} samples)</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Holdout RMSE</div>
            <div class="kpi-value">${ev ? ev.rmse : "--"}</div>
            <div class="kpi-meta">Root mean squared error</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">MAPE</div>
            <div class="kpi-value">${ev ? `${ev.mape_pct}%` : "--"}</div>
            <div class="kpi-meta">Mean absolute % error</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Band Coverage</div>
            <div class="kpi-value">${ev ? `${ev.coverage_pct}%` : "--"}</div>
            <div class="kpi-meta">Within ±25% prediction tolerance</div>
          </div>
        </div>

        <${ChartCanvas} type="line" data=${lineData} height=${270} />
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Actual vs Predicted Validation</h3>
              <p class="card-subtitle">Observed demo slices compared against baseline forecast</p>
            </div>
          </div>
          <${ChartCanvas} type="line" data=${avpData} height=${240} />
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Forecast Demand by Food Category</h3>
              <p class="card-subtitle">Aggregated across campus zones</p>
            </div>
          </div>
          <${ChartCanvas} type="bar" data=${catChart} height=${240} />
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Structured Intelligence Insights & AI Explanation</h3>
            <p class="card-subtitle">
              ${insightsData?.ai_explanation?.provider} (${insightsData?.ai_explanation?.mode})
            </p>
          </div>
        </div>
        <div class="alert-banner info">${insightsData?.ai_explanation?.summary || "No insight summary available."}</div>
        <div class="stack-sm">
          ${(insightsData?.insights || []).map(
            (ins, idx) => html`
              <div key=${idx} style=${{ padding: "12px", border: "1px solid var(--border-subtle)", borderRadius: "10px" }}>
                <div style=${{ display: "flex", justifyContent: "space-between", gap: "8px", flexWrap: "wrap" }}>
                  <strong>${ins.title}</strong>
                  <div style=${{ display: "flex", gap: "6px" }}>
                    <${StatusBadge} status=${ins.truth_label} />
                    <span class="badge badge-neutral">Confidence ${Math.round(ins.confidence_score * 100)}%</span>
                  </div>
                </div>
                <p style=${{ margin: "6px 0", color: "var(--text-secondary)" }}>${ins.description}</p>
                <div style=${{ fontSize: "12px", color: "var(--text-muted)" }}>
                  <strong>Recommended action:</strong> ${ins.recommended_interpretation} · Source: ${ins.data_source}
                </div>
              </div>
            `
          )}
        </div>
      </div>
    </div>
  `;
}
