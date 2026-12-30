import { apiFetch } from "../api.js";
import { ChartCanvas, DemoBadge, StatusBadge, html } from "../components/Charts.js";
const { useState, useEffect } = window.React;

export function EventsCalendarPage({ activeCampusId, mapData, onRefreshAll }) {
  const [evData, setEvData] = useState(null);
  const [form, setForm] = useState({
    zone_id: mapData?.zones?.[0]?.id || "",
    title: "",
    event_type: "examination",
    description: "",
    starts_at: "2026-12-20T09:00",
    ends_at: "2026-12-21T22:00",
    expected_attendance: "1200",
    demand_multiplier: "1.45",
  });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function loadEvents() {
    const res = await apiFetch(`/api/v1/events?campus_id=${activeCampusId}`, { skipAuth: true });
    setEvData(res);
  }

  useEffect(() => {
    if (activeCampusId) loadEvents();
  }, [activeCampusId]);

  async function addEvent(e) {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await apiFetch("/api/v1/events", {
        method: "POST",
        body: {
          campus_id: activeCampusId,
          zone_id: form.zone_id || null,
          title: form.title,
          event_type: form.event_type,
          description: form.description,
          starts_at: new Date(form.starts_at).toISOString(),
          ends_at: new Date(form.ends_at).toISOString(),
          expected_attendance: Number(form.expected_attendance),
          demand_multiplier: Number(form.demand_multiplier),
        },
      });
      setMsg("Campus event added as a Hunger Forecast signal.");
      setForm({ ...form, title: "", description: "" });
      await loadEvents();
      await onRefreshAll();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  const scenarios = evData?.scenario_comparisons || [];
  const scenChart = {
    labels: scenarios.map((s) => s.scenario.replaceAll("_", " ")),
    datasets: [
      { label: "Total Peak Demand", data: scenarios.map((s) => s.total_peak_demand_units), backgroundColor: "#fc8019" },
      { label: "Available Capacity", data: scenarios.map((s) => s.total_available_capacity_units), backgroundColor: "#15803d" },
    ],
  };

  return html`
    <div class="stack-md">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Event & Examination Scenario Comparison</h2>
            <p class="card-subtitle">Authorized admin events drive forecast multipliers; never inferred automatically</p>
          </div>
          <${DemoBadge} text="SCENARIO SIMULATION" />
        </div>
        <${ChartCanvas} type="bar" data=${scenChart} height=${260} />
        <div class="table-wrap" style=${{ marginTop: "14px" }}>
          <table>
            <thead>
              <tr>
                <th>Scenario</th>
                <th>Multiplier</th>
                <th>Campus Peak Demand</th>
                <th>Active Capacity</th>
                <th>Net Gap</th>
                <th>Hottest Zone</th>
              </tr>
            </thead>
            <tbody>
              ${scenarios.map(
                (s) => html`
                  <tr key=${s.scenario}>
                    <td><strong>${s.scenario.replaceAll("_", " ")}</strong></td>
                    <td>${s.multiplier}x</td>
                    <td>${s.total_peak_demand_units} /hr</td>
                    <td>${s.total_available_capacity_units} /hr</td>
                    <td><${StatusBadge} status=${s.net_campus_gap > 0 ? "critical" : "verified"} label=${s.net_campus_gap > 0 ? `+${s.net_campus_gap}` : "Covered"} /></td>
                    <td>${s.hottest_zone}</td>
                  </tr>
                `
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div class="grid-2">
        <form class="card form-grid" onSubmit=${addEvent}>
          <h3 class="card-title">Add Examination, Festival, or Campus Event</h3>
          ${msg && html`<div class="alert-banner success">${msg}</div>`}
          ${err && html`<div class="alert-banner error">${err}</div>`}
          <div class="grid-2">
            <div class="field">
              <label>Event Type</label>
              <select value=${form.event_type} onChange=${(e) => setForm({ ...form, event_type: e.target.value })}>
                <option value="examination">Examination Schedule</option>
                <option value="festival">College Festival</option>
                <option value="sports">Sports Event</option>
                <option value="cultural">Cultural Event</option>
                <option value="hostel_reopening">Hostel Reopening</option>
                <option value="gathering">Large Campus Gathering</option>
              </select>
            </div>
            <div class="field">
              <label>Primary Zone</label>
              <select value=${form.zone_id} onChange=${(e) => setForm({ ...form, zone_id: e.target.value })}>
                <option value="">All Zones</option>
                ${(mapData?.zones || []).map((z) => html`<option value=${z.id}>${z.name}</option>`)}
              </select>
            </div>
          </div>
          <div class="field">
            <label>Event Title</label>
            <input required value=${form.title} onInput=${(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g. Mid-Semester Exam Late-Night Study Sprint" />
          </div>
          <div class="grid-2">
            <div class="field">
              <label>Starts At</label>
              <input type="datetime-local" required value=${form.starts_at} onInput=${(e) => setForm({ ...form, starts_at: e.target.value })} />
            </div>
            <div class="field">
              <label>Ends At</label>
              <input type="datetime-local" required value=${form.ends_at} onInput=${(e) => setForm({ ...form, ends_at: e.target.value })} />
            </div>
          </div>
          <div class="grid-2">
            <div class="field">
              <label>Expected Attendance</label>
              <input type="number" required value=${form.expected_attendance} onInput=${(e) => setForm({ ...form, expected_attendance: e.target.value })} />
            </div>
            <div class="field">
              <label>Demand Multiplier (e.g. 1.45)</label>
              <input type="number" step="0.05" min="0.5" max="5" required value=${form.demand_multiplier} onInput=${(e) => setForm({ ...form, demand_multiplier: e.target.value })} />
            </div>
          </div>
          <button class="btn btn-primary" type="submit">Schedule Event Signal (Admin)</button>
        </form>

        <div class="card">
          <h3 class="card-title" style=${{ marginBottom: "10px" }}>Scheduled Events & Academic Calendar</h3>
          <div class="stack-sm">
            ${(evData?.events || []).map(
              (ev) => html`
                <div key=${ev.id} style=${{ padding: "10px", border: "1px solid var(--border-subtle)", borderRadius: "8px" }}>
                  <div style=${{ display: "flex", justifyContent: "space-between" }}>
                    <strong>${ev.title}</strong>
                    <${StatusBadge} status=${ev.status === "active" ? "warning" : "info"} label=${`${ev.demand_multiplier}x · ${ev.status}`} />
                  </div>
                  <div style=${{ fontSize: "12px", color: "var(--text-muted)" }}>
                    ${ev.zone_name} · Attendance ~${ev.expected_attendance} · Source: ${ev.source_type}
                  </div>
                </div>
              `
            )}
            ${(evData?.academic_calendar || []).map(
              (cal) => html`
                <div key=${cal.id} style=${{ padding: "10px", background: "var(--bg-subtle)", borderRadius: "8px" }}>
                  <strong>${cal.term_name} — ${cal.phase_type}</strong>
                  <div style=${{ fontSize: "12px", color: "var(--text-muted)" }}>
                    ${cal.start_date} to ${cal.end_date} · Late-night multiplier: ${cal.late_night_demand_factor}x
                  </div>
                </div>
              `
            )}
          </div>
        </div>
      </div>
    </div>
  `;
}

export function TrustVerificationPage({ activeCampusId, mapData, user, onRefreshAll }) {
  const [trustData, setTrustData] = useState(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function loadTrust() {
    const res = await apiFetch(`/api/v1/trust?campus_id=${activeCampusId}`, { skipAuth: true });
    setTrustData(res);
  }

  useEffect(() => {
    if (activeCampusId) loadTrust();
  }, [activeCampusId]);

  async function verifyEntity(entityType, entityId, state) {
    setMsg("");
    setErr("");
    try {
      await apiFetch("/api/v1/trust/verify", {
        method: "POST",
        body: {
          campus_id: activeCampusId,
          entity_type: entityType,
          entity_id: entityId,
          verification_state: state,
          verification_notes: `Verified via Trust Console (${state})`,
        },
      });
      setMsg(`Updated verification state for ${entityId} → ${state}.`);
      await loadTrust();
      await onRefreshAll();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  return html`
    <div class="stack-md">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Food Trust & Campus Information Verification</h2>
            <p class="card-subtitle">${trustData?.notice}</p>
          </div>
          <${DemoBadge} text="NO UNSUPPORTED CERTIFICATIONS" />
        </div>
        ${msg && html`<div class="alert-banner success">${msg}</div>`}
        ${err && html`<div class="alert-banner error">${err}</div>`}
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Entity</th>
                <th>Type</th>
                <th>State</th>
                <th>Freshness</th>
                <th>Reliability</th>
                <th>Operator Confirmed</th>
                <th>Admin Action</th>
              </tr>
            </thead>
            <tbody>
              ${(trustData?.verifications || []).map(
                (t) => html`
                  <tr key=${t.id}>
                    <td><strong>${t.entity_name}</strong></td>
                    <td>${t.entity_type}</td>
                    <td><${StatusBadge} status=${t.verification_state} /></td>
                    <td>${t.freshness_hours}h ago</td>
                    <td>${Math.round(t.reliability_score * 100)}%</td>
                    <td>${t.confirmed_by_operator ? "Yes" : "No"}</td>
                    <td>
                      ${["campus_admin", "platform_admin"].includes(user?.role) &&
                      html`
                        <div style=${{ display: "flex", gap: "6px" }}>
                          <button class="btn btn-primary btn-sm" onClick=${() => verifyEntity(t.entity_type, t.entity_id, "verified")}>Mark Verified</button>
                          <button class="btn btn-secondary btn-sm" onClick=${() => verifyEntity(t.entity_type, t.entity_id, "needs_review")}>Flag Review</button>
                        </div>
                      `}
                    </td>
                  </tr>
                `
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

export function BusinessIntelligencePage({ campuses, user }) {
  const [filterCampus, setFilterCampus] = useState("");
  const [days, setDays] = useState("7");
  const [overview, setOverview] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [rstMetrics, setRstMetrics] = useState(null);
  const [err, setErr] = useState("");

  async function loadBI() {
    setErr("");
    try {
      const qs = new URLSearchParams();
      if (filterCampus) qs.set("campus_id", filterCampus);
      qs.set("days", days);
      const [ov, cmp, rst] = await Promise.all([
        apiFetch(`/api/v1/analytics/overview?${qs.toString()}`),
        apiFetch("/api/v1/analytics/campus"),
        apiFetch(`/api/v1/analytics/restaurants${filterCampus ? `?campus_id=${filterCampus}` : ""}`),
      ]);
      setOverview(ov);
      setComparison(cmp);
      setRstMetrics(rst);
    } catch (e2) {
      setErr(e2.message);
    }
  }

  useEffect(() => {
    loadBI();
  }, [filterCampus, days, user?.role]);

  async function downloadCSV() {
    const res = await apiFetch(`/api/v1/analytics/operations?export=csv${filterCampus ? `&campus_id=${filterCampus}` : ""}`, {
      rawResponse: true,
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "campusos-operations-demo.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  if (err) {
    return html`<div class="alert-banner warning"><strong>Executive BI Access Restricted:</strong> ${err}. Sign in as Business Analyst, Campus Admin, or Platform Admin to inspect aggregated KPIs.</div>`;
  }

  const k = overview?.kpis || {};
  const trend = overview?.trend || [];
  const trendChart = {
    labels: trend.map((t) => t.date),
    datasets: [
      { label: "Forecast Accuracy %", data: trend.map((t) => t.forecast_accuracy_pct), borderColor: "#15803d", tension: 0.25 },
      { label: "Capacity Utilization %", data: trend.map((t) => t.capacity_utilization_pct), borderColor: "#fc8019", tension: 0.25 },
      { label: "Availability Mismatch %", data: trend.map((t) => t.availability_mismatch_pct), borderColor: "#b91c1c", tension: 0.25 },
    ],
  };

  return html`
    <div class="stack-md">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Swiggy Business Intelligence Executive Dashboard</h2>
            <p class="card-subtitle">${overview?.data_label}</p>
          </div>
          <div style=${{ display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center" }}>
            <${DemoBadge} text="DEMO DATA · NOT OFFICIAL SWIGGY METRICS" />
            <select value=${filterCampus} onChange=${(e) => setFilterCampus(e.target.value)} style=${{ padding: "6px 8px", borderRadius: "8px" }}>
              <option value="">All Campuses</option>
              ${campuses.map((c) => html`<option value=${c.id}>${c.short_name}</option>`)}
            </select>
            <select value=${days} onChange=${(e) => setDays(e.target.value)} style=${{ padding: "6px 8px", borderRadius: "8px" }}>
              <option value="7">Last 7 days</option>
              <option value="14">Last 14 days</option>
            </select>
            <button class="btn btn-secondary btn-sm" onClick=${downloadCSV}>Export CSV</button>
          </div>
        </div>

        <div class="grid-4">
          <div class="kpi-card"><div class="kpi-label">Active Campuses</div><div class="kpi-value">${k.active_campuses ?? "--"}</div><div class="kpi-meta">Campus Adoption: ${k.campus_adoption_pct ?? 0}%</div></div>
          <div class="kpi-card"><div class="kpi-label">Participating Students</div><div class="kpi-value">${k.active_participating_students ?? "--"}</div><div class="kpi-meta">Repeat Usage: ${k.repeat_usage_pct ?? 0}%</div></div>
          <div class="kpi-card"><div class="kpi-label">Participating Outlets</div><div class="kpi-value">${k.participating_restaurants ?? "--"}</div><div class="kpi-meta">Capacity Util: ${k.restaurant_capacity_utilization_pct ?? 0}%</div></div>
          <div class="kpi-card"><div class="kpi-label">Forecast Coverage / Acc</div><div class="kpi-value">${k.demand_forecast_coverage_pct ?? 0}% / ${k.forecast_accuracy_pct ?? 0}%</div><div class="kpi-meta">Availability Mismatch: ${k.availability_mismatch_pct ?? 0}%</div></div>
          <div class="kpi-card"><div class="kpi-label">Delivery Issue Rate</div><div class="kpi-value">${k.delivery_issue_rate_pct ?? 0}%</div><div class="kpi-meta">Failed Handovers: ${k.failed_handovers_pct ?? 0}%</div></div>
          <div class="kpi-card"><div class="kpi-label">Sample Order Volume</div><div class="kpi-value">${k.completed_orders_sample ?? 0}</div><div class="kpi-meta">Synthetic demonstration sample</div></div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <h3 class="card-title" style=${{ marginBottom: "10px" }}>Operational Performance Trend (DEMO DATA)</h3>
          <${ChartCanvas} type="line" data=${trendChart} height=${250} />
        </div>

        <div class="card">
          <h3 class="card-title" style=${{ marginBottom: "10px" }}>Multi-Campus Comparison</h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Campus</th>
                  <th>Students</th>
                  <th>Outlets</th>
                  <th>Accuracy</th>
                  <th>Alerts</th>
                </tr>
              </thead>
              <tbody>
                ${(comparison?.campuses || []).map(
                  (c) => html`
                    <tr key=${c.campus_id}>
                      <td><strong>${c.campus_name}</strong></td>
                      <td>${c.active_students}</td>
                      <td>${c.participating_restaurants}</td>
                      <td>${c.forecast_accuracy_pct}%</td>
                      <td>${c.active_alerts}</td>
                    </tr>
                  `
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card">
        <h3 class="card-title" style=${{ marginBottom: "10px" }}>Restaurant Capacity Utilization Summary (DEMO DATA)</h3>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Outlet</th>
                <th>Type</th>
                <th>Status</th>
                <th>Prep Time</th>
                <th>Active / Max</th>
                <th>Load %</th>
              </tr>
            </thead>
            <tbody>
              ${(rstMetrics?.restaurants || []).map(
                (r) => html`
                  <tr key=${r.restaurant_id}>
                    <td><strong>${r.name}</strong></td>
                    <td>${r.outlet_type}</td>
                    <td><${StatusBadge} status=${r.operating_status} /></td>
                    <td>${r.avg_prep_minutes} min</td>
                    <td>${r.active_orders_per_hour} / ${r.max_orders_per_hour}</td>
                    <td><${StatusBadge} status=${r.capacity_status} label=${`${r.kitchen_load_pct}%`} /></td>
                  </tr>
                `
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

export function CampusAdminPage({ activeCampusId, mapData, user, onRefreshAll }) {
  const [zoneForm, setZoneForm] = useState({ code: "", name: "", zone_type: "academic_core", center_lat: "28.4748", center_lng: "77.4848", active_population_estimate: "400" });
  const [bldForm, setBldForm] = useState({ zone_id: mapData?.zones?.[0]?.id || "", name: "", building_type: "academic", floors: "3", capacity_estimate: "350", lat: "28.4747", lng: "77.4842", access_notes: "" });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function addZone(e) {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/api/v1/campuses/${activeCampusId}/zones`, {
        method: "POST",
        body: {
          ...zoneForm,
          center_lat: Number(zoneForm.center_lat),
          center_lng: Number(zoneForm.center_lng),
          active_population_estimate: Number(zoneForm.active_population_estimate),
        },
      });
      setMsg("New campus zone mapped.");
      setZoneForm({ ...zoneForm, code: "", name: "" });
      await onRefreshAll();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  async function addBuilding(e) {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/api/v1/campuses/${activeCampusId}/buildings`, {
        method: "POST",
        body: {
          ...bldForm,
          floors: Number(bldForm.floors),
          capacity_estimate: Number(bldForm.capacity_estimate),
          lat: Number(bldForm.lat),
          lng: Number(bldForm.lng),
        },
      });
      setMsg("Building added to Campus Twin.");
      setBldForm({ ...bldForm, name: "", access_notes: "" });
      await onRefreshAll();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  async function toggleGate(gate) {
    setMsg("");
    setErr("");
    const nextStatus = gate.accessibility_status === "open" ? "restricted" : "open";
    try {
      await apiFetch(`/api/v1/campuses/${activeCampusId}/gates/${gate.id}`, {
        method: "PATCH",
        body: { accessibility_status: nextStatus, verification_status: "verified" },
      });
      setMsg(`Gate ${gate.gate_code} updated to ${nextStatus}.`);
      await onRefreshAll();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  return html`
    <div class="stack-md">
      ${msg && html`<div class="alert-banner success">${msg}</div>`}
      ${err && html`<div class="alert-banner error">${err}</div>`}
      ${!["campus_admin", "platform_admin"].includes(user?.role) &&
      html`<div class="alert-banner warning">Campus Administration mutations require Campus Admin or Platform Admin role.</div>`}

      <div class="grid-2">
        <form class="card form-grid" onSubmit=${addZone}>
          <h3 class="card-title">Map Campus Demand Zone</h3>
          <div class="grid-2">
            <div class="field"><label>Zone Code</label><input required value=${zoneForm.code} onInput=${(e) => setZoneForm({ ...zoneForm, code: e.target.value })} placeholder="e.g. SPORTS-QUAD" /></div>
            <div class="field"><label>Zone Type</label>
              <select value=${zoneForm.zone_type} onChange=${(e) => setZoneForm({ ...zoneForm, zone_type: e.target.value })}>
                <option value="hostel_cluster">Hostel Cluster</option>
                <option value="academic_core">Academic Core</option>
                <option value="mess_hub">Mess Hub</option>
                <option value="gate_corridor">Gate Corridor</option>
                <option value="commercial_fringe">Commercial Fringe</option>
              </select>
            </div>
          </div>
          <div class="field"><label>Zone Name</label><input required value=${zoneForm.name} onInput=${(e) => setZoneForm({ ...zoneForm, name: e.target.value })} placeholder="e.g. Sports Complex Courtyard" /></div>
          <div class="grid-3">
            <div class="field"><label>Lat</label><input required value=${zoneForm.center_lat} onInput=${(e) => setZoneForm({ ...zoneForm, center_lat: e.target.value })} /></div>
            <div class="field"><label>Lng</label><input required value=${zoneForm.center_lng} onInput=${(e) => setZoneForm({ ...zoneForm, center_lng: e.target.value })} /></div>
            <div class="field"><label>Est. Population</label><input type="number" required value=${zoneForm.active_population_estimate} onInput=${(e) => setZoneForm({ ...zoneForm, active_population_estimate: e.target.value })} /></div>
          </div>
          <button class="btn btn-primary" type="submit">Add Campus Zone</button>
        </form>

        <form class="card form-grid" onSubmit=${addBuilding}>
          <h3 class="card-title">Map Campus Building / Hostel Block</h3>
          <div class="grid-2">
            <div class="field"><label>Building Name</label><input required value=${bldForm.name} onInput=${(e) => setBldForm({ ...bldForm, name: e.target.value })} placeholder="e.g. Engineering Block C" /></div>
            <div class="field"><label>Type</label>
              <select value=${bldForm.building_type} onChange=${(e) => setBldForm({ ...bldForm, building_type: e.target.value })}>
                <option value="academic">Academic</option>
                <option value="hostel">Hostel</option>
                <option value="mess">Mess</option>
                <option value="library">Library</option>
                <option value="sports">Sports</option>
                <option value="admin">Admin</option>
              </select>
            </div>
          </div>
          <div class="grid-3">
            <div class="field"><label>Zone</label>
              <select value=${bldForm.zone_id} onChange=${(e) => setBldForm({ ...bldForm, zone_id: e.target.value })}>
                ${(mapData?.zones || []).map((z) => html`<option value=${z.id}>${z.name}</option>`)}
              </select>
            </div>
            <div class="field"><label>Lat</label><input required value=${bldForm.lat} onInput=${(e) => setBldForm({ ...bldForm, lat: e.target.value })} /></div>
            <div class="field"><label>Lng</label><input required value=${bldForm.lng} onInput=${(e) => setBldForm({ ...bldForm, lng: e.target.value })} /></div>
          </div>
          <div class="field"><label>Access Notes</label><input value=${bldForm.access_notes} onInput=${(e) => setBldForm({ ...bldForm, access_notes: e.target.value })} /></div>
          <button class="btn btn-primary" type="submit">Add Verified Building</button>
        </form>
      </div>

      <div class="card">
        <h3 class="card-title" style=${{ marginBottom: "10px" }}>Gate Access Control</h3>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Code</th><th>Name</th><th>Status</th><th>Hours / Policy</th><th>Action</th></tr>
            </thead>
            <tbody>
              ${(mapData?.gates || []).map(
                (g) => html`
                  <tr key=${g.id}>
                    <td><strong>${g.gate_code}</strong></td>
                    <td>${g.name}</td>
                    <td><${StatusBadge} status=${g.accessibility_status} /></td>
                    <td>${g.operating_hours_note}</td>
                    <td><button class="btn btn-secondary btn-sm" onClick=${() => toggleGate(g)}>Toggle Open / Restricted</button></td>
                  </tr>
                `
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

export function UserManagementPage({ user }) {
  const [users, setUsers] = useState([]);
  const [audit, setAudit] = useState([]);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  async function loadUsers() {
    setErr("");
    try {
      const [u, a] = await Promise.all([apiFetch("/api/v1/admin/users"), apiFetch("/api/v1/admin/audit")]);
      setUsers(u.users || []);
      setAudit(a.entries || []);
    } catch (e2) {
      setErr(e2.message);
    }
  }

  useEffect(() => {
    loadUsers();
  }, [user?.role]);

  async function changeRole(userId, nextRole) {
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/api/v1/admin/users/${userId}/role`, {
        method: "PATCH",
        body: { role: nextRole, is_verified: true },
      });
      setMsg(`Updated role for ${userId} to ${nextRole}.`);
      await loadUsers();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  if (err && !users.length) {
    return html`<div class="alert-banner warning"><strong>Governance Restricted:</strong> ${err}. Sign in as Campus Admin or Platform Admin.</div>`;
  }

  return html`
    <div class="stack-md">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">User & RBAC Permission Management</h2>
            <p class="card-subtitle">6-role tenant-isolated governance model (Role updates require Platform Admin)</p>
          </div>
        </div>
        ${msg && html`<div class="alert-banner success">${msg}</div>`}
        ${err && html`<div class="alert-banner error">${err}</div>`}
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>User</th><th>Email</th><th>Role</th><th>Verified</th><th>Update Role</th></tr>
            </thead>
            <tbody>
              ${users.map(
                (u) => html`
                  <tr key=${u.id}>
                    <td><strong>${u.full_name}</strong></td>
                    <td>${u.email}</td>
                    <td><${StatusBadge} status="info" label=${u.role} /></td>
                    <td><${StatusBadge} status=${u.is_verified ? "verified" : "pending"} label=${u.is_verified ? "Verified" : "Unverified"} /></td>
                    <td>
                      <select
                        value=${u.role}
                        onChange=${(e) => changeRole(u.id, e.target.value)}
                        style=${{ padding: "4px 6px", borderRadius: "6px" }}
                      >
                        <option value="student">student</option>
                        <option value="restaurant_operator">restaurant_operator</option>
                        <option value="campus_admin">campus_admin</option>
                        <option value="delivery_ops_viewer">delivery_ops_viewer</option>
                        <option value="business_analyst">business_analyst</option>
                        <option value="platform_admin">platform_admin</option>
                      </select>
                    </td>
                  </tr>
                `
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <h3 class="card-title" style=${{ marginBottom: "10px" }}>Immutable Audit Trail</h3>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Time</th><th>Actor Role</th><th>Action</th><th>Resource</th></tr>
            </thead>
            <tbody>
              ${audit.slice(0, 15).map(
                (a) => html`
                  <tr key=${a.id}>
                    <td>${new Date(a.created_at).toLocaleString()}</td>
                    <td>${a.actor_role}</td>
                    <td><code>${a.action}</code></td>
                    <td>${a.resource_type}: ${a.resource_id}</td>
                  </tr>
                `
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

export function SettingsHealthPage() {
  const [health, setHealth] = useState(null);

  useEffect(() => {
    apiFetch("/api/v1/system/health", { skipAuth: true }).then(setHealth).catch(() => {});
  }, []);

  return html`
    <div class="stack-md">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Settings & Integration Health</h2>
            <p class="card-subtitle">${health?.disclaimer || "Independent student prototype."}</p>
          </div>
          <${StatusBadge} status="verified" label=${health?.status || "loading"} />
        </div>
        <div class="grid-3" style=${{ marginBottom: "14px" }}>
          <div class="kpi-card"><div class="kpi-label">Database Dialect</div><div class="kpi-value">${health?.database_dialect || "--"}</div><div class="kpi-meta">Alembic migrations enabled</div></div>
          <div class="kpi-card"><div class="kpi-label">AI Service Mode</div><div class="kpi-value">${health?.ai_service?.provider || "--"}</div><div class="kpi-meta">${health?.ai_service?.policy}</div></div>
          <div class="kpi-card"><div class="kpi-label">OpenAPI Documentation</div><div class="kpi-value"><a href="/docs" target="_blank">/docs</a></div><div class="kpi-meta">Interactive Swagger schema</div></div>
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Integration / Service</th><th>Status</th><th>Mode</th><th>Notes</th></tr>
            </thead>
            <tbody>
              ${(health?.integrations || []).map(
                (item, idx) => html`
                  <tr key=${idx}>
                    <td><strong>${item.name}</strong></td>
                    <td><${StatusBadge} status=${item.status === "active" || item.status === "configured" ? "verified" : "warning"} label=${item.status} /></td>
                    <td><code>${item.mode}</code></td>
                    <td>${item.notes}</td>
                  </tr>
                `
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}
