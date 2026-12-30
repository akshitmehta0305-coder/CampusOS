import { apiFetch, saveSession } from "../api.js";
import { DemoBadge, StatusBadge, html } from "../components/Charts.js";
const { useState } = window.React;

const DEMO_ROLES = [
  { email: "student@dgi-demo.edu", label: "Student", desc: "Explore Campus Twin, view forecasts, report outlet/mess issues" },
  { email: "operator@dgi-demo.edu", label: "Restaurant Operator", desc: "Manage owned outlet capacity, prep time & availability" },
  { email: "campusadmin@dgi-demo.edu", label: "Campus Admin", desc: "Map campus entities, verify reports, manage exam events" },
  { email: "deliveryops@dgi-demo.edu", label: "Delivery Ops", desc: "Inspect gate friction, handover bays & log delivery issues" },
  { email: "analyst@dgi-demo.edu", label: "Business Analyst", desc: "Executive multi-campus KPIs, comparisons & CSV export" },
  { email: "platformadmin@dgi-demo.edu", label: "Platform Admin", desc: "Full multi-campus governance & role permissions" },
];

export function LandingPage({ onNavigate, onDemoLogin, campuses, activeCampus }) {
  return html`
    <div class="stack-md">
      <div class="hero-panel">
        <div style=${{ display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center" }}>
          <span class="badge badge-demo">INDEPENDENT STUDENT CONCEPT · DEMO DATA</span>
          <span class="badge" style=${{ background: "rgba(255,255,255,0.14)", color: "#fff" }}>
            Pilot: ${activeCampus?.short_name || "Dronacharya Group of Institutions"}
          </span>
        </div>
        <h2>Don't just deliver food to campuses.<br />Understand how an entire campus eats, moves and demands food.</h2>
        <p>
          <strong>Swiggy CampusOS</strong> turns every participating college into a measurable, understandable and
          intelligently coordinated food ecosystem—connecting geospatial campus twins, demand forecasting, and
          real-time restaurant capacity coordination.
        </p>
        <div style=${{ display: "flex", gap: "10px", marginTop: "18px", flexWrap: "wrap" }}>
          <button class="btn btn-primary" onClick=${() => onNavigate("campus-twin")}>
            Open Campus Twin Map
          </button>
          <button class="btn btn-secondary" onClick=${() => onNavigate("hunger-forecast")}>
            Inspect Hunger Forecast
          </button>
          <button class="btn btn-secondary" onClick=${() => onNavigate("auth")}>
            Switch Demo Role / Sign In
          </button>
        </div>
      </div>

      <div class="grid-3">
        <div class="card">
          <div class="card-header">
            <div>
              <span class="badge badge-info">PILLAR 1</span>
              <h3 class="card-title" style=${{ marginTop: "8px" }}>CAMPUS TWIN — See the campus</h3>
            </div>
          </div>
          <p class="card-subtitle">
            Geospatial map of campus boundaries, hostel blocks, academic cores, gates, access rules, food outlets, and
            live demand hotspots with admin-controlled verification.
          </p>
          <button class="btn btn-secondary btn-sm" style=${{ marginTop: "10px" }} onClick=${() => onNavigate("campus-twin")}>
            Explore Twin →
          </button>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <span class="badge badge-warning">PILLAR 2</span>
              <h3 class="card-title" style=${{ marginTop: "8px" }}>HUNGER FORECAST — Predict demand</h3>
            </div>
          </div>
          <p class="card-subtitle">
            Explainable temporal & Ridge regression forecasts across zones and meal categories, incorporating exam weeks,
            campus events, and transparent actual-vs-predicted evaluation.
          </p>
          <button class="btn btn-secondary btn-sm" style=${{ marginTop: "10px" }} onClick=${() => onNavigate("hunger-forecast")}>
            View Forecasts →
          </button>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <span class="badge badge-verified">PILLAR 3</span>
              <h3 class="card-title" style=${{ marginTop: "8px" }}>DEMAND EXCHANGE — Coordinate supply</h3>
            </div>
          </div>
          <p class="card-subtitle">
            Restaurant capacity controls, prep-time synchronization, supply-demand gap alerts, and gate-level delivery
            friction intelligence built for campus operations.
          </p>
          <button class="btn btn-secondary btn-sm" style=${{ marginTop: "10px" }} onClick=${() => onNavigate("restaurant-dashboard")}>
            Open Demand Exchange →
          </button>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Instant Signature Demo Role Launch</h3>
            <p class="card-subtitle">
              Reproducible walkthrough across all 6 RBAC roles for ${campuses.length} mapped sample campus(es).
            </p>
          </div>
          <${DemoBadge} text="DEMO CREDENTIALS" />
        </div>
        <div class="grid-3">
          ${DEMO_ROLES.map(
            (r) => html`
              <div class="kpi-card" key=${r.email}>
                <div style=${{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <strong>${r.label}</strong>
                  <button class="btn btn-primary btn-sm" onClick=${() => onDemoLogin(r.email)}>
                    Enter as ${r.label.split(" ")[0]}
                  </button>
                </div>
                <p class="kpi-meta" style=${{ marginTop: "6px" }}>${r.desc}</p>
              </div>
            `
          )}
        </div>
      </div>
    </div>
  `;
}

export function AuthPage({ campuses, onAuthenticated, onDemoLogin }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("student@dgi-demo.edu");
  const [password, setPassword] = useState("CampusOSDemo#2026");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("student");
  const [campusId, setCampusId] = useState(campuses[0]?.id || "");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const path = mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const body =
        mode === "login"
          ? { email, password }
          : { email, password, full_name: fullName, role, campus_id: campusId || null };
      const session = await apiFetch(path, { method: "POST", body, skipAuth: true });
      saveSession(session);
      onAuthenticated(session);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return html`
    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">${mode === "login" ? "Sign In to Swiggy CampusOS" : "Register CampusOS Account"}</h2>
            <p class="card-subtitle">Role-based access with JWT + scrypt authentication</p>
          </div>
          <button
            class="btn btn-secondary btn-sm"
            onClick=${() => {
              setError("");
              setMode(mode === "login" ? "register" : "login");
            }}
          >
            ${mode === "login" ? "Create account" : "Back to sign in"}
          </button>
        </div>

        ${error && html`<div class="alert-banner error">${error}</div>`}

        <form class="form-grid" onSubmit=${handleSubmit}>
          ${mode === "register" &&
          html`
            <div class="field">
              <label for="auth-name">Full Name</label>
              <input id="auth-name" required value=${fullName} onInput=${(e) => setFullName(e.target.value)} placeholder="e.g. Ananya Verma" />
            </div>
          `}
          <div class="field">
            <label for="auth-email">Email</label>
            <input id="auth-email" type="email" required value=${email} onInput=${(e) => setEmail(e.target.value)} />
          </div>
          <div class="field">
            <label for="auth-pass">Password (min 10 chars)</label>
            <input id="auth-pass" type="password" required minlength="10" value=${password} onInput=${(e) => setPassword(e.target.value)} />
          </div>
          ${mode === "register" &&
          html`
            <div class="field">
              <label for="auth-role">Account Role</label>
              <select id="auth-role" value=${role} onChange=${(e) => setRole(e.target.value)}>
                <option value="student">Student</option>
                <option value="restaurant_operator">Restaurant Operator</option>
                <option value="delivery_ops_viewer">Delivery Operations Viewer</option>
              </select>
            </div>
            <div class="field">
              <label for="auth-campus">Primary Campus</label>
              <select id="auth-campus" value=${campusId} onChange=${(e) => setCampusId(e.target.value)}>
                ${campuses.map((c) => html`<option value=${c.id}>${c.short_name} (${c.city})</option>`)}
              </select>
            </div>
          `}
          <button class="btn btn-primary" type="submit" disabled=${loading}>
            ${loading ? "Authenticating..." : mode === "login" ? "Sign In" : "Register & Enter"}
          </button>
        </form>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Demo Persona Switcher</h3>
            <p class="card-subtitle">Test role boundaries and walk through the Signature Scenario</p>
          </div>
          <${DemoBadge} />
        </div>
        <div class="stack-sm">
          ${DEMO_ROLES.map(
            (r) => html`
              <div
                key=${r.email}
                style=${{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "10px",
                  border: "1px solid var(--border-subtle)",
                  borderRadius: "8px",
                  gap: "10px",
                }}
              >
                <div>
                  <strong>${r.label}</strong>
                  <div style=${{ fontSize: "12px", color: "var(--text-muted)" }}>${r.email} · ${r.desc}</div>
                </div>
                <button class="btn btn-secondary btn-sm" onClick=${() => onDemoLogin(r.email)}>Use Role</button>
              </div>
            `
          )}
        </div>
      </div>
    </div>
  `;
}

export function CampusOnboardingPage({ campuses, activeCampusId, onSelectCampus, onRefreshCampuses, user }) {
  const [form, setForm] = useState({
    slug: "",
    name: "",
    short_name: "",
    city: "Greater Noida",
    state: "Uttar Pradesh",
    center_lat: "28.4700",
    center_lng: "77.4900",
    student_population_estimate: "2500",
  });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function handleCreate(e) {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const created = await apiFetch("/api/v1/campuses", {
        method: "POST",
        body: {
          ...form,
          center_lat: Number(form.center_lat),
          center_lng: Number(form.center_lng),
          student_population_estimate: Number(form.student_population_estimate),
          is_demo_data: true,
        },
      });
      setMsg(`Onboarded ${created.name} (${created.id}).`);
      setForm({ ...form, slug: "", name: "", short_name: "" });
      await onRefreshCampuses();
      onSelectCampus(created.id);
    } catch (e2) {
      setErr(e2.message);
    }
  }

  return html`
    <div class="stack-md">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Registered Campus Ecosystem Tenants</h2>
            <p class="card-subtitle">Multi-campus architecture supporting independent boundaries, zones, and forecasts</p>
          </div>
          <${DemoBadge} text="SAMPLE PILOT TENANTS" />
        </div>
        <div class="grid-2">
          ${campuses.map(
            (c) => html`
              <div
                key=${c.id}
                class="kpi-card"
                style=${{
                  borderColor: c.id === activeCampusId ? "var(--swiggy-orange)" : "var(--border-subtle)",
                  borderWidth: c.id === activeCampusId ? "2px" : "1px",
                }}
              >
                <div style=${{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <strong>${c.name}</strong>
                  <${StatusBadge} status=${c.verification_status} />
                </div>
                <div class="kpi-meta" style=${{ margin: "6px 0 10px" }}>
                  ${c.city}, ${c.state} · Est. Pop: ${c.student_population_estimate.toLocaleString()} · Anchor:
                  ${c.center_lat.toFixed(4)}, ${c.center_lng.toFixed(4)}
                </div>
                <button
                  class="btn ${c.id === activeCampusId ? "btn-primary" : "btn-secondary"} btn-sm"
                  onClick=${() => onSelectCampus(c.id)}
                >
                  ${c.id === activeCampusId ? "Active Campus" : "Switch to Campus"}
                </button>
              </div>
            `
          )}
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Onboard Additional Campus</h3>
            <p class="card-subtitle">Requires Campus Admin or Platform Admin role (tenant-isolated)</p>
          </div>
        </div>
        ${msg && html`<div class="alert-banner success">${msg}</div>`}
        ${err && html`<div class="alert-banner error">${err}</div>`}
        ${!["campus_admin", "platform_admin"].includes(user?.role) &&
        html`<div class="alert-banner info">Sign in as Campus Admin or Platform Admin to register new campuses.</div>`}
        <form class="form-grid grid-2" onSubmit=${handleCreate}>
          <div class="field">
            <label>Slug (lowercase-hyphen)</label>
            <input required value=${form.slug} onInput=${(e) => setForm({ ...form, slug: e.target.value })} placeholder="e.g. knowledge-park-campus-3" />
          </div>
          <div class="field">
            <label>Official / Pilot Campus Name</label>
            <input required value=${form.name} onInput=${(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Knowledge Park Pilot Campus" />
          </div>
          <div class="field">
            <label>Short Name</label>
            <input required value=${form.short_name} onInput=${(e) => setForm({ ...form, short_name: e.target.value })} placeholder="e.g. KP Pilot 3" />
          </div>
          <div class="field">
            <label>Student Population Estimate</label>
            <input type="number" required value=${form.student_population_estimate} onInput=${(e) => setForm({ ...form, student_population_estimate: e.target.value })} />
          </div>
          <div class="field">
            <label>Center Latitude</label>
            <input required value=${form.center_lat} onInput=${(e) => setForm({ ...form, center_lat: e.target.value })} />
          </div>
          <div class="field">
            <label>Center Longitude</label>
            <input required value=${form.center_lng} onInput=${(e) => setForm({ ...form, center_lng: e.target.value })} />
          </div>
          <div style=${{ gridColumn: "1 / -1" }}>
            <button class="btn btn-primary" type="submit">Register Campus Tenant</button>
          </div>
        </form>
      </div>
    </div>
  `;
}

export function StudentDashboardPage({ mapData, forecastData, reports, insightsData, onNavigate }) {
  const restaurants = mapData?.restaurants || [];
  const zones = mapData?.zones || [];
  const gates = mapData?.gates || [];
  const openCount = restaurants.filter((r) => r.operating_status === "open").length;
  const busyCount = restaurants.filter((r) => r.operating_status === "busy").length;
  const restrictedGates = gates.filter((g) => g.accessibility_status !== "open").length;

  return html`
    <div class="stack-md">
      <div class="grid-4">
        <div class="kpi-card">
          <div class="kpi-label">Active Campus Outlets</div>
          <div class="kpi-value">${openCount} open · ${busyCount} busy</div>
          <div class="kpi-meta">${restaurants.length} total mapped outlets</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Mapped Campus Zones</div>
          <div class="kpi-value">${zones.length}</div>
          <div class="kpi-meta">Hostel, academic, mess & food strip</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Gate Access Advisories</div>
          <div class="kpi-value">${restrictedGates} restricted</div>
          <div class="kpi-meta">Check handover bays before ordering</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Recent Availability Reports</div>
          <div class="kpi-value">${reports.length}</div>
          <div class="kpi-meta">Verified separated from unconfirmed</div>
        </div>
      </div>

      ${insightsData?.ai_explanation?.summary &&
      html`
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Live Campus Intelligence Brief</h3>
              <p class="card-subtitle">Provider: ${insightsData.ai_explanation.provider} (${insightsData.ai_explanation.mode})</p>
            </div>
            <${DemoBadge} text="DEMO SIGNALS" />
          </div>
          <p style=${{ margin: 0 }}>${insightsData.ai_explanation.summary}</p>
        </div>
      `}

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Outlet & Mess Operating Status</h3>
              <p class="card-subtitle">Prep times & verified vs sample status</p>
            </div>
            <button class="btn btn-secondary btn-sm" onClick=${() => onNavigate("campus-twin")}>View on Map</button>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Outlet</th>
                  <th>Status</th>
                  <th>Prep</th>
                  <th>Trust</th>
                </tr>
              </thead>
              <tbody>
                ${restaurants.map(
                  (r) => html`
                    <tr key=${r.id}>
                      <td>
                        <strong>${r.name}</strong>
                        <div style=${{ fontSize: "12px", color: "var(--text-muted)" }}>${r.cuisine_summary}</div>
                      </td>
                      <td><${StatusBadge} status=${r.operating_status} /></td>
                      <td>${r.avg_prep_minutes} min</td>
                      <td><${StatusBadge} status=${r.verification_status} /></td>
                    </tr>
                  `
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Gate Handover & Crowd Signals</h3>
              <p class="card-subtitle">Current zone pressure & entry-point access</p>
            </div>
            <button class="btn btn-primary btn-sm" onClick=${() => onNavigate("availability-reports")}>Report Availability Issue</button>
          </div>
          <div class="stack-sm">
            ${gates.map(
              (g) => html`
                <div key=${g.id} style=${{ padding: "10px", border: "1px solid var(--border-subtle)", borderRadius: "8px" }}>
                  <div style=${{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <strong>${g.name} (${g.gate_code})</strong>
                    <${StatusBadge} status=${g.accessibility_status} />
                  </div>
                  <div style=${{ fontSize: "12px", color: "var(--text-muted)", marginTop: "4px" }}>${g.operating_hours_note}</div>
                </div>
              `
            )}
            ${(forecastData?.heatmap || []).slice(0, 3).map(
              (h) => html`
                <div key=${h.zone_id} style=${{ padding: "10px", background: "var(--bg-subtle)", borderRadius: "8px" }}>
                  <div style=${{ display: "flex", justifyContent: "space-between" }}>
                    <strong>${h.zone_name}</strong>
                    <span>Peak ~${h.peak_demand_units} orders/hr</span>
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
