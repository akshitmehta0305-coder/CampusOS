import { apiFetch } from "../api.js";
import { ChartCanvas, DemoBadge, StatusBadge, html } from "../components/Charts.js";
const { useState, useEffect } = window.React;

export function RestaurantDashboardPage({ activeCampusId, mapData, forecastData, reports, user, onRefreshAll, onNavigate }) {
  const allRestaurants = mapData?.restaurants || [];
  const zones = mapData?.zones || [];
  const [selectedId, setSelectedId] = useState(allRestaurants[0]?.id || "");
  const [availItem, setAvailItem] = useState("Late-Night Maggi & Chai Counter");
  const [availStatus, setAvailStatus] = useState("available");
  const [opStatus, setOpStatus] = useState("open");
  const [availNote, setAvailNote] = useState("");
  const [regOpen, setRegOpen] = useState(false);
  const [regForm, setRegForm] = useState({
    name: "",
    zone_id: zones[0]?.id || "",
    outlet_type: "external_partner",
    cuisine_summary: "",
    lat: String(mapData?.campus?.center_lat || 28.4744),
    lng: String(mapData?.campus?.center_lng || 77.4840),
    max_orders_per_hour: "45",
  });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    if (allRestaurants.length && !allRestaurants.some((r) => r.id === selectedId)) {
      const preferred = allRestaurants.find((r) => r.id === "RST-DGI-03") || allRestaurants[0];
      setSelectedId(preferred.id);
    }
  }, [allRestaurants.length]);

  const activeRst = allRestaurants.find((r) => r.id === selectedId) || allRestaurants[0];
  const zoneHeat = (forecastData?.heatmap || []).find((h) => h.zone_id === activeRst?.zone_id);
  const outletReports = (reports || []).filter((r) => r.restaurant_id === activeRst?.id);

  async function updateAvailability(e) {
    e.preventDefault();
    if (!activeRst) return;
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/api/v1/restaurants/${activeRst.id}/availability`, {
        method: "PATCH",
        body: {
          operating_status: opStatus,
          item_or_category_name: availItem,
          availability_status: availStatus,
          note: availNote,
        },
      });
      setMsg(`Updated availability & status for ${activeRst.name}.`);
      await onRefreshAll();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  async function registerOutlet(e) {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const created = await apiFetch("/api/v1/restaurants", {
        method: "POST",
        body: {
          campus_id: activeCampusId,
          zone_id: regForm.zone_id || null,
          name: regForm.name,
          outlet_type: regForm.outlet_type,
          cuisine_summary: regForm.cuisine_summary,
          lat: Number(regForm.lat),
          lng: Number(regForm.lng),
          max_orders_per_hour: Number(regForm.max_orders_per_hour),
        },
      });
      setMsg(`Registered ${created.name}.`);
      setRegOpen(false);
      setSelectedId(created.id);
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
            <h2 class="card-title">Campus Demand Exchange — Restaurant Operational Dashboard</h2>
            <p class="card-subtitle">
              Anticipate zone demand spikes, confirm item availability, and coordinate kitchen capacity. (Aggregated signals only; zero student PII.)
            </p>
          </div>
          <div style=${{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
            <${DemoBadge} />
            <select value=${selectedId} onChange=${(e) => setSelectedId(e.target.value)} style=${{ padding: "6px 10px", borderRadius: "8px" }}>
              ${allRestaurants.map((r) => html`<option value=${r.id}>${r.name} (${r.operating_status})</option>`)}
            </select>
            <button class="btn btn-secondary btn-sm" onClick=${() => setRegOpen(!regOpen)}>Register New Outlet</button>
          </div>
        </div>

        ${msg && html`<div class="alert-banner success">${msg}</div>`}
        ${err && html`<div class="alert-banner error">${err}</div>`}
        ${user?.role === "restaurant_operator" &&
        html`<div class="alert-banner info">Operator RBAC active: demo operator owns <strong>Roll & Bowl Kitchen</strong> and manages <strong>Midnight Chai & Maggi Hub</strong>. Trying to mutate other outlets returns HTTP 403.</div>`}

        ${regOpen &&
        html`
          <form class="card" style=${{ marginBottom: "14px", background: "var(--bg-subtle)" }} onSubmit=${registerOutlet}>
            <h4 style=${{ margin: "0 0 10px" }}>Register Campus / Partner Food Outlet</h4>
            <div class="form-grid grid-3">
              <div class="field">
                <label>Outlet Name</label>
                <input required value=${regForm.name} onInput=${(e) => setRegForm({ ...regForm, name: e.target.value })} placeholder="e.g. Hostel Grill Express" />
              </div>
              <div class="field">
                <label>Campus Zone</label>
                <select value=${regForm.zone_id} onChange=${(e) => setRegForm({ ...regForm, zone_id: e.target.value })}>
                  ${zones.map((z) => html`<option value=${z.id}>${z.name}</option>`)}
                </select>
              </div>
              <div class="field">
                <label>Cuisine Summary</label>
                <input required value=${regForm.cuisine_summary} onInput=${(e) => setRegForm({ ...regForm, cuisine_summary: e.target.value })} placeholder="e.g. Rolls, Bowls, Tea" />
              </div>
              <div class="field">
                <label>Max Orders / Hr</label>
                <input type="number" required value=${regForm.max_orders_per_hour} onInput=${(e) => setRegForm({ ...regForm, max_orders_per_hour: e.target.value })} />
              </div>
              <div class="field">
                <label>Latitude</label>
                <input required value=${regForm.lat} onInput=${(e) => setRegForm({ ...regForm, lat: e.target.value })} />
              </div>
              <div class="field">
                <label>Longitude</label>
                <input required value=${regForm.lng} onInput=${(e) => setRegForm({ ...regForm, lng: e.target.value })} />
              </div>
            </div>
            <div style=${{ marginTop: "10px", display: "flex", gap: "8px" }}>
              <button class="btn btn-primary btn-sm" type="submit">Create Outlet</button>
              <button class="btn btn-secondary btn-sm" type="button" onClick=${() => setRegOpen(false)}>Cancel</button>
            </div>
          </form>
        `}

        ${activeRst &&
        html`
          <div class="grid-4">
            <div class="kpi-card">
              <div class="kpi-label">Operating Status</div>
              <div class="kpi-value"><${StatusBadge} status=${activeRst.operating_status} /></div>
              <div class="kpi-meta">Prep SLA: ${activeRst.avg_prep_minutes} min</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Kitchen Load</div>
              <div class="kpi-value">${activeRst.capacity?.kitchen_load_pct ?? 0}%</div>
              <div class="kpi-meta">${activeRst.capacity?.active_orders_per_hour ?? 0} / ${activeRst.capacity?.max_orders_per_hour ?? 0} orders/hr</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Zone Forecast Peak</div>
              <div class="kpi-value">${zoneHeat ? `${zoneHeat.peak_demand_units}/hr` : "--"}</div>
              <div class="kpi-meta">${zoneHeat ? zoneHeat.zone_name : "Unassigned zone"}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Zone Supply Gap</div>
              <div class="kpi-value">${zoneHeat ? `${zoneHeat.peak_supply_gap > 0 ? `+${zoneHeat.peak_supply_gap}` : zoneHeat.peak_supply_gap}` : "--"}</div>
              <div class="kpi-meta">
                <button class="btn btn-primary btn-sm" style=${{ marginTop: "4px" }} onClick=${() => onNavigate("restaurant-capacity")}>
                  Adjust Capacity →
                </button>
              </div>
            </div>
          </div>
        `}
      </div>

      ${activeRst &&
      html`
        <div class="grid-2">
          <form class="card form-grid" onSubmit=${updateAvailability}>
            <div class="card-header">
              <div>
                <h3 class="card-title">Confirm Outlet & Category Availability</h3>
                <p class="card-subtitle">Restaurant-confirmed updates appear separately from student reports</p>
              </div>
            </div>
            <div class="field">
              <label>Outlet Operating Status</label>
              <select value=${opStatus} onChange=${(e) => setOpStatus(e.target.value)}>
                <option value="open">Open</option>
                <option value="busy">Busy (High Queue)</option>
                <option value="paused">Temporarily Paused</option>
                <option value="closed">Closed</option>
              </select>
            </div>
            <div class="field">
              <label>Food Item or Category</label>
              <input required value=${availItem} onInput=${(e) => setAvailItem(e.target.value)} />
            </div>
            <div class="field">
              <label>Category Availability</label>
              <select value=${availStatus} onChange=${(e) => setAvailStatus(e.target.value)}>
                <option value="available">Available</option>
                <option value="limited">Limited Stock</option>
                <option value="unavailable">Temporarily Unavailable</option>
              </select>
            </div>
            <div class="field">
              <label>Operational Note</label>
              <input value=${availNote} onInput=${(e) => setAvailNote(e.target.value)} placeholder="e.g. Fresh paneer batch ready for evening rush" />
            </div>
            <button class="btn btn-primary" type="submit">Publish Operator Confirmation</button>
          </form>

          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Availability Feed & Student Reports for ${activeRst.name}</h3>
                <p class="card-subtitle">Cross-check student flags against operator status</p>
              </div>
            </div>
            <div class="stack-sm">
              ${(activeRst.availability || []).map(
                (a, idx) => html`
                  <div key=${idx} style=${{ padding: "10px", border: "1px solid var(--border-subtle)", borderRadius: "8px" }}>
                    <div style=${{ display: "flex", justifyContent: "space-between" }}>
                      <strong>${a.item_or_category_name}</strong>
                      <${StatusBadge} status=${a.availability_status === "available" ? "verified" : "warning"} label=${a.availability_status} />
                    </div>
                    <div style=${{ fontSize: "12px", color: "var(--text-muted)" }}>Source: ${a.source_type} · ${a.note || "No note"}</div>
                  </div>
                `
              )}
              ${outletReports.length > 0 && html`<strong style=${{ marginTop: "6px" }}>Recent Student Reports</strong>`}
              ${outletReports.map(
                (r) => html`
                  <div key=${r.id} style=${{ padding: "10px", background: "var(--bg-subtle)", borderRadius: "8px" }}>
                    <div style=${{ display: "flex", justifyContent: "space-between" }}>
                      <strong>${r.title}</strong>
                      <${StatusBadge} status=${r.moderation_status} />
                    </div>
                    <div style=${{ fontSize: "12px", color: "var(--text-muted)" }}>${r.description}</div>
                  </div>
                `
              )}
            </div>
          </div>
        </div>
      `}
    </div>
  `;
}

export function RestaurantCapacityPage({ mapData, forecastData, onRefreshAll }) {
  const restaurants = mapData?.restaurants || [];
  const [rstId, setRstId] = useState("RST-DGI-03");
  const current = restaurants.find((r) => r.id === rstId) || restaurants[0];

  const [maxOrd, setMaxOrd] = useState(String(current?.capacity?.max_orders_per_hour || 45));
  const [activeOrd, setActiveOrd] = useState(String(current?.capacity?.active_orders_per_hour || 24));
  const [prepMin, setPrepMin] = useState(String(current?.capacity?.current_prep_minutes || 16));
  const [staff, setStaff] = useState("5");
  const [statusVal, setStatusVal] = useState(current?.operating_status || "open");
  const [notes, setNotes] = useState("Added evening prep station to absorb exam demand");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    if (current) {
      setMaxOrd(String(current.capacity?.max_orders_per_hour ?? 45));
      setActiveOrd(String(current.capacity?.active_orders_per_hour ?? 20));
      setPrepMin(String(current.capacity?.current_prep_minutes ?? current.avg_prep_minutes));
      setStatusVal(current.operating_status || "open");
    }
  }, [rstId]);

  async function saveCapacity(e) {
    e.preventDefault();
    if (!current) return;
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/api/v1/restaurants/${current.id}/capacity`, {
        method: "PATCH",
        body: {
          max_orders_per_hour: Number(maxOrd),
          active_orders_per_hour: Number(activeOrd),
          current_prep_minutes: Number(prepMin),
          staff_available: Number(staff),
          operating_status: statusVal,
          notes,
        },
      });
      setMsg(`Capacity updated for ${current.name}. Hunger Forecast & Supply Gap alerts refreshed automatically.`);
      await onRefreshAll();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  const heatmap = forecastData?.heatmap || [];
  const barData = {
    labels: restaurants.map((r) => r.name.replace(" (Demo)", "")),
    datasets: [
      { label: "Max Capacity (orders/hr)", data: restaurants.map((r) => r.capacity?.max_orders_per_hour || 0), backgroundColor: "#15803d" },
      { label: "Active Load (orders/hr)", data: restaurants.map((r) => r.capacity?.active_orders_per_hour || 0), backgroundColor: "#fc8019" },
    ],
  };

  return html`
    <div class="stack-md">
      <div class="grid-2">
        <form class="card form-grid" onSubmit=${saveCapacity}>
          <div class="card-header">
            <div>
              <h2 class="card-title">Restaurant Preparation Capacity Control</h2>
              <p class="card-subtitle">Updating capacity dynamically recalculates campus zone supply-demand deficits</p>
            </div>
            <${DemoBadge} />
          </div>
          ${msg && html`<div class="alert-banner success">${msg}</div>`}
          ${err && html`<div class="alert-banner error">${err}</div>`}

          <div class="field">
            <label>Select Outlet</label>
            <select value=${rstId} onChange=${(e) => setRstId(e.target.value)}>
              ${restaurants.map((r) => html`<option value=${r.id}>${r.name} (Load ${r.capacity?.kitchen_load_pct ?? 0}%)</option>`)}
            </select>
          </div>
          <div class="grid-2">
            <div class="field">
              <label>Max Preparation Capacity (orders/hr)</label>
              <input type="number" min="1" max="2000" required value=${maxOrd} onInput=${(e) => setMaxOrd(e.target.value)} />
            </div>
            <div class="field">
              <label>Current Active Load (orders/hr)</label>
              <input type="number" min="0" max="2000" required value=${activeOrd} onInput=${(e) => setActiveOrd(e.target.value)} />
            </div>
          </div>
          <div class="grid-3">
            <div class="field">
              <label>Expected Prep Time (min)</label>
              <input type="number" min="3" max="120" required value=${prepMin} onInput=${(e) => setPrepMin(e.target.value)} />
            </div>
            <div class="field">
              <label>Kitchen Staff On Shift</label>
              <input type="number" min="0" max="200" required value=${staff} onInput=${(e) => setStaff(e.target.value)} />
            </div>
            <div class="field">
              <label>Operating Status</label>
              <select value=${statusVal} onChange=${(e) => setStatusVal(e.target.value)}>
                <option value="open">Open</option>
                <option value="busy">Busy</option>
                <option value="paused">Paused</option>
                <option value="closed">Closed</option>
              </select>
            </div>
          </div>
          <div class="field">
            <label>Shift Note</label>
            <input value=${notes} onInput=${(e) => setNotes(e.target.value)} />
          </div>
          <button class="btn btn-primary" type="submit">Update Capacity & Re-Sync Forecast</button>
        </form>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Campus Supply vs Load Snapshot</h3>
              <p class="card-subtitle">All campus outlets</p>
            </div>
          </div>
          <${ChartCanvas} type="bar" data=${barData} height=${260} />
          <div class="stack-sm" style=${{ marginTop: "12px" }}>
            ${heatmap.slice(0, 3).map(
              (h) => html`
                <div key=${h.zone_id} style=${{ display: "flex", justifyContent: "space-between", fontSize: "12.5px" }}>
                  <span>${h.zone_name}</span>
                  <strong>Peak ${h.peak_demand_units}/hr vs Cap ${h.available_capacity_units}/hr</strong>
                </div>
              `
            )}
          </div>
        </div>
      </div>
    </div>
  `;
}

export function DeliveryIntelligencePage({ activeCampusId, mapData, onRefreshAll }) {
  const [delivData, setDelivData] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [issueForm, setIssueForm] = useState({
    zone_id: mapData?.zones?.[0]?.id || "ZON-DGI-HOSTEL",
    gate_id: mapData?.gates?.[1]?.id || "GAT-DGI-02",
    issue_type: "handover_delay",
    severity: "medium",
    description: "",
    failed_handover: false,
  });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function loadDelivery() {
    const [z, a] = await Promise.all([
      apiFetch(`/api/v1/delivery/zones?campus_id=${activeCampusId}`, { skipAuth: true }),
      apiFetch(`/api/v1/delivery/analytics?campus_id=${activeCampusId}`, { skipAuth: true }),
    ]);
    setDelivData(z);
    setAnalytics(a);
  }

  useEffect(() => {
    if (activeCampusId) loadDelivery();
  }, [activeCampusId]);

  async function submitIssue(e) {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await apiFetch("/api/v1/delivery/issues", {
        method: "POST",
        body: { ...issueForm, campus_id: activeCampusId },
      });
      setMsg("Simulated delivery friction issue logged and zone friction score updated.");
      setIssueForm({ ...issueForm, description: "" });
      await loadDelivery();
      await onRefreshAll();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  async function resolveIssue(issueId) {
    try {
      await apiFetch(`/api/v1/delivery/issues/${issueId}?status_value=resolved`, { method: "PATCH" });
      await loadDelivery();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  const summary = analytics?.summary || {};
  return html`
    <div class="stack-md">
      <div class="alert-banner warning">
        <strong>SIMULATED OPERATIONS:</strong> ${delivData?.disclaimer || "Simulated delivery intelligence; never represents live Swiggy dispatch."}
      </div>

      <div class="grid-4">
        <div class="kpi-card">
          <div class="kpi-label">Avg Navigation Friction</div>
          <div class="kpi-value">${summary.avg_navigation_friction ?? "--"}</div>
          <div class="kpi-meta">0.0 smooth → 1.0 severe</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Avg Handover Wait</div>
          <div class="kpi-value">${summary.avg_handover_minutes ?? "--"} min</div>
          <div class="kpi-meta">Gate-to-student handover duration</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Failed Handover Rate</div>
          <div class="kpi-value">${summary.avg_failed_handover_pct ?? "--"}%</div>
          <div class="kpi-meta">Simulated campus sample</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Open Delivery Issues</div>
          <div class="kpi-value">${summary.open_issues_count ?? 0}</div>
          <div class="kpi-meta">${summary.total_issues_logged ?? 0} total logged</div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Gate Handover Bays & Friction Zones</h3>
              <p class="card-subtitle">Entry-point accessibility and active campus restrictions</p>
            </div>
            <${DemoBadge} text="SIMULATED" />
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Handover Point</th>
                  <th>Gate Status</th>
                  <th>Friction</th>
                  <th>Failed %</th>
                </tr>
              </thead>
              <tbody>
                ${(delivData?.delivery_zones || []).map(
                  (d) => html`
                    <tr key=${d.id}>
                      <td>
                        <strong>${d.handover_point_name}</strong>
                        <div style=${{ fontSize: "12px", color: "var(--text-muted)" }}>${d.zone_name} · ${d.avg_handover_minutes}m avg</div>
                      </td>
                      <td><${StatusBadge} status=${d.gate_accessibility} /></td>
                      <td>${d.navigation_friction_score}</td>
                      <td>${d.failed_handover_rate_pct}%</td>
                    </tr>
                  `
                )}
              </tbody>
            </table>
          </div>
          <div class="stack-sm" style=${{ marginTop: "12px" }}>
            <strong>Active Access Rules</strong>
            ${(delivData?.access_rules || []).map(
              (r) => html`
                <div key=${r.id} style=${{ padding: "8px", background: "var(--bg-subtle)", borderRadius: "8px", fontSize: "12.5px" }}>
                  <strong>${r.title}</strong> (${r.start_time}–${r.end_time}): ${r.description}
                </div>
              `
            )}
          </div>
        </div>

        <form class="card form-grid" onSubmit=${submitIssue}>
          <div class="card-header">
            <div>
              <h3 class="card-title">Log Delivery Friction / Handover Issue</h3>
              <p class="card-subtitle">Feeds directly into campus operational alerts</p>
            </div>
          </div>
          ${msg && html`<div class="alert-banner success">${msg}</div>`}
          ${err && html`<div class="alert-banner error">${err}</div>`}
          <div class="grid-2">
            <div class="field">
              <label>Campus Zone</label>
              <select value=${issueForm.zone_id} onChange=${(e) => setIssueForm({ ...issueForm, zone_id: e.target.value })}>
                ${(mapData?.zones || []).map((z) => html`<option value=${z.id}>${z.name}</option>`)}
              </select>
            </div>
            <div class="field">
              <label>Entry Gate</label>
              <select value=${issueForm.gate_id} onChange=${(e) => setIssueForm({ ...issueForm, gate_id: e.target.value })}>
                ${(mapData?.gates || []).map((g) => html`<option value=${g.id}>${g.name}</option>`)}
              </select>
            </div>
          </div>
          <div class="grid-2">
            <div class="field">
              <label>Issue Type</label>
              <select value=${issueForm.issue_type} onChange=${(e) => setIssueForm({ ...issueForm, issue_type: e.target.value })}>
                <option value="gate_blocked">Gate Blocked</option>
                <option value="handover_delay">Handover Delay</option>
                <option value="security_hold">Security Hold</option>
                <option value="wrong_pin">Incorrect Map Pin</option>
                <option value="student_unreachable">Student Unreachable</option>
                <option value="road_closure">Road Closure</option>
              </select>
            </div>
            <div class="field">
              <label>Severity</label>
              <select value=${issueForm.severity} onChange=${(e) => setIssueForm({ ...issueForm, severity: e.target.value })}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>
          </div>
          <div class="field">
            <label>Issue Details</label>
            <textarea required minlength="8" rows="2" value=${issueForm.description} onInput=${(e) => setIssueForm({ ...issueForm, description: e.target.value })} placeholder="Describe gate closure, queue delay, or handover restriction..."></textarea>
          </div>
          <label style=${{ display: "flex", gap: "8px", alignItems: "center", fontSize: "13px" }}>
            <input type="checkbox" checked=${issueForm.failed_handover} onChange=${(e) => setIssueForm({ ...issueForm, failed_handover: e.target.checked })} />
            Resulted in failed handover
          </label>
          <button class="btn btn-primary" type="submit">Log Simulated Delivery Issue</button>
        </form>
      </div>

      <div class="card">
        <h3 class="card-title" style=${{ marginBottom: "10px" }}>Logged Delivery Issues</h3>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Zone</th>
                <th>Type</th>
                <th>Severity</th>
                <th>Description</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              ${(analytics?.issues || []).map(
                (i) => html`
                  <tr key=${i.id}>
                    <td>${i.zone_name}</td>
                    <td>${i.issue_type}</td>
                    <td><${StatusBadge} status=${i.severity === "high" ? "critical" : "warning"} label=${i.severity} /></td>
                    <td>${i.description}</td>
                    <td><${StatusBadge} status=${i.status === "resolved" ? "verified" : "pending"} label=${i.status} /></td>
                    <td>
                      ${i.status !== "resolved" &&
                      html`<button class="btn btn-secondary btn-sm" onClick=${() => resolveIssue(i.id)}>Mark Resolved</button>`}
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

export function AvailabilityReportsPage({ activeCampusId, mapData, reports, user, onRefreshAll, messOnly = false }) {
  const zones = mapData?.zones || [];
  const restaurants = mapData?.restaurants || [];
  const [form, setForm] = useState({
    zone_id: zones[0]?.id || "",
    restaurant_id: messOnly ? "RST-DGI-02" : restaurants[0]?.id || "",
    report_type: messOnly ? "mess_status" : "category_unavailable",
    title: "",
    description: "",
    reported_status: "limited",
    ttl_hours: "6",
  });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function submitReport(e) {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch("/api/v1/reports", {
        method: "POST",
        body: {
          campus_id: activeCampusId,
          zone_id: form.zone_id || null,
          restaurant_id: form.restaurant_id || null,
          report_type: form.report_type,
          title: form.title,
          description: form.description,
          reported_status: form.reported_status,
          ttl_hours: Number(form.ttl_hours),
        },
      });
      setMsg(
        `Report ${res.id} submitted (${res.moderation_status}). Duplicate detected: ${res.duplicate_detected ? "Yes" : "No"} · Expires: ${new Date(res.expires_at).toLocaleTimeString()}`
      );
      setForm({ ...form, title: "", description: "" });
      await onRefreshAll();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  async function moderate(reportId, decision) {
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/api/v1/reports/${reportId}/verify`, {
        method: "PATCH",
        body: { decision, notes: `Moderated via UI (${decision})` },
      });
      setMsg(`Report ${reportId} updated (${decision}).`);
      await onRefreshAll();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  const filtered = messOnly
    ? reports.filter((r) => r.report_type === "mess_status" || r.restaurant_id === "RST-DGI-02")
    : reports;

  return html`
    <div class="stack-md">
      ${messOnly &&
      html`
        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Mess Availability Intelligence</h2>
              <p class="card-subtitle">Distinguishes mess-confirmed schedules from student queue & availability reports</p>
            </div>
            <${DemoBadge} />
          </div>
          <div class="grid-3">
            <div class="kpi-card">
              <div class="kpi-label">Central Mess Status</div>
              <div class="kpi-value">Open (Sample)</div>
              <div class="kpi-meta">Breakfast 08:00 · Lunch 12:30 · Dinner 19:30</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Active Thali Window</div>
              <div class="kpi-value">Normal Flow</div>
              <div class="kpi-meta">~92/120 meals/hr capacity</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Student Mess Reports</div>
              <div class="kpi-value">${filtered.length}</div>
              <div class="kpi-meta">Auto-expires after TTL window</div>
            </div>
          </div>
        </div>
      `}

      <div class="grid-2">
        <form class="card form-grid" onSubmit=${submitReport}>
          <div class="card-header">
            <div>
              <h3 class="card-title">${messOnly ? "Report Mess Queue / Closure" : "Submit Food Availability or Access Report"}</h3>
              <p class="card-subtitle">Includes duplicate detection, abuse prevention, and TTL expiration</p>
            </div>
          </div>
          ${msg && html`<div class="alert-banner success">${msg}</div>`}
          ${err && html`<div class="alert-banner error">${err}</div>`}
          <div class="grid-2">
            <div class="field">
              <label>Report Type</label>
              <select value=${form.report_type} onChange=${(e) => setForm({ ...form, report_type: e.target.value })}>
                <option value="outlet_open">Outlet Open</option>
                <option value="outlet_closed">Outlet Closed</option>
                <option value="category_unavailable">Category Unavailable</option>
                <option value="incorrect_hours">Incorrect Operating Hours</option>
                <option value="access_issue">Campus Access Issue</option>
                <option value="mess_status">Mess Availability / Queue</option>
                <option value="campus_correction">Campus Map Correction</option>
              </select>
            </div>
            <div class="field">
              <label>Reported State</label>
              <select value=${form.reported_status} onChange=${(e) => setForm({ ...form, reported_status: e.target.value })}>
                <option value="open">Open / Available</option>
                <option value="limited">Limited / Long Queue</option>
                <option value="unavailable">Unavailable</option>
                <option value="closed">Closed</option>
              </select>
            </div>
          </div>
          <div class="grid-2">
            <div class="field">
              <label>Campus Zone</label>
              <select value=${form.zone_id} onChange=${(e) => setForm({ ...form, zone_id: e.target.value })}>
                <option value="">Campus-wide</option>
                ${zones.map((z) => html`<option value=${z.id}>${z.name}</option>`)}
              </select>
            </div>
            <div class="field">
              <label>Outlet / Mess</label>
              <select value=${form.restaurant_id} onChange=${(e) => setForm({ ...form, restaurant_id: e.target.value })}>
                <option value="">General Campus</option>
                ${restaurants.map((r) => html`<option value=${r.id}>${r.name}</option>`)}
              </select>
            </div>
          </div>
          <div class="field">
            <label>Headline</label>
            <input required minlength="4" value=${form.title} onInput=${(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g. Midnight Maggi counter out of cheese & 25m queue" />
          </div>
          <div class="field">
            <label>Observation Details</label>
            <textarea required minlength="8" rows="2" value=${form.description} onInput=${(e) => setForm({ ...form, description: e.target.value })} placeholder="What did you observe and at which counter/gate?"></textarea>
          </div>
          <button class="btn btn-primary" type="submit">Submit Availability Report</button>
        </form>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Verification & Moderation Queue</h3>
              <p class="card-subtitle">Student reports remain labeled unconfirmed until admin/operator verifies</p>
            </div>
          </div>
          <div class="stack-sm" style=${{ maxHeight: "480px", overflowY: "auto" }}>
            ${filtered.map(
              (r) => html`
                <div key=${r.id} style=${{ padding: "12px", border: "1px solid var(--border-subtle)", borderRadius: "10px" }}>
                  <div style=${{ display: "flex", justifyContent: "space-between", gap: "8px", flexWrap: "wrap" }}>
                    <strong>${r.title}</strong>
                    <div style=${{ display: "flex", gap: "6px" }}>
                      <${StatusBadge} status=${r.moderation_status} />
                      <span class="badge badge-neutral">${r.source_label}</span>
                    </div>
                  </div>
                  <p style=${{ margin: "6px 0", fontSize: "12.5px", color: "var(--text-secondary)" }}>${r.description}</p>
                  <div style=${{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                    ${r.restaurant_name || r.zone_name || "Campus"} · Abuse score: ${r.abuse_score} · Expires:
                    ${new Date(r.expires_at).toLocaleTimeString()}
                  </div>
                  ${["campus_admin", "platform_admin", "restaurant_operator"].includes(user?.role) &&
                  r.moderation_status === "pending" &&
                  html`
                    <div style=${{ display: "flex", gap: "6px", marginTop: "8px" }}>
                      <button class="btn btn-primary btn-sm" onClick=${() => moderate(r.id, "confirm")}>Verify</button>
                      <button class="btn btn-secondary btn-sm" onClick=${() => moderate(r.id, "dispute")}>Dispute</button>
                      <button class="btn btn-secondary btn-sm" onClick=${() => moderate(r.id, "reject")}>Reject</button>
                    </div>
                  `}
                </div>
              `
            )}
          </div>
        </div>
      </div>
    </div>
  `;
}

export function MessAvailabilityPage(props) {
  return AvailabilityReportsPage({ ...props, messOnly: true });
}
