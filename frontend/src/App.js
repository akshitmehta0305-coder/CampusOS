import { apiFetch, loadSession, saveSession } from "./api.js";
import { DemoBadge, html } from "./components/Charts.js";
import { AuthPage, CampusOnboardingPage, LandingPage, StudentDashboardPage } from "./pages/CoreScreens.js";
import { CampusTwinPage, DemandHeatmapPage, HungerForecastPage } from "./pages/TwinAndForecastPages.js";
import {
  AvailabilityReportsPage,
  DeliveryIntelligencePage,
  MessAvailabilityPage,
  RestaurantCapacityPage,
  RestaurantDashboardPage,
} from "./pages/ExchangeAndOpsPages.js";
import {
  BusinessIntelligencePage,
  CampusAdminPage,
  EventsCalendarPage,
  SettingsHealthPage,
  TrustVerificationPage,
  UserManagementPage,
} from "./pages/GovernanceAndBIPages.js";

const { useEffect, useState } = window.React;

const NAV_GROUPS = [
  {
    section: "Core Experience",
    items: [
      { id: "landing", label: "Product Vision" },
      { id: "student-dashboard", label: "Student Dashboard" },
      { id: "campus-twin", label: "Campus Twin Map" },
      { id: "demand-heatmap", label: "Demand Heatmap" },
      { id: "hunger-forecast", label: "Hunger Forecast" },
    ],
  },
  {
    section: "Campus Operations",
    items: [
      { id: "restaurant-dashboard", label: "Restaurant Dashboard", roles: ["restaurant_operator", "campus_admin", "platform_admin"] },
      { id: "restaurant-capacity", label: "Prep Capacity Control", roles: ["restaurant_operator", "campus_admin", "platform_admin"] },
      { id: "delivery-intelligence", label: "Delivery Intelligence" },
      { id: "availability-reports", label: "Availability Reports" },
      { id: "mess-availability", label: "Mess Intelligence" },
    ],
  },
  {
    section: "Governance & BI",
    items: [
      { id: "events-calendar", label: "Events & Exams" },
      { id: "trust-verification", label: "Trust Verification" },
      { id: "business-intelligence", label: "Swiggy BI Executive", roles: ["business_analyst", "platform_admin", "campus_admin"] },
      { id: "campus-admin", label: "Campus Admin Console", roles: ["campus_admin", "platform_admin"] },
      { id: "campus-onboarding", label: "Campus Onboarding", roles: ["campus_admin", "platform_admin"] },
      { id: "user-management", label: "Users & Audit", roles: ["platform_admin", "campus_admin"] },
      { id: "settings-health", label: "Settings & Health" },
      { id: "auth", label: "Demo Roles / Sign In" },
    ],
  },
];

const WALKTHROUGH_STEPS = [
  { id: "w1", label: "1–3. Student → Campus Twin", page: "campus-twin", email: "student@dgi-demo.edu" },
  { id: "w2", label: "4. Student Reports Issue", page: "availability-reports", email: "student@dgi-demo.edu" },
  { id: "w3", label: "5. Admin Verifies Report", page: "availability-reports", email: "campusadmin@dgi-demo.edu" },
  { id: "w4", label: "6–7. Hunger Forecast", page: "hunger-forecast", email: "campusadmin@dgi-demo.edu", scenario: "exam_week" },
  { id: "w5", label: "8–10. Operator Capacity", page: "restaurant-capacity", email: "operator@dgi-demo.edu" },
  { id: "w6", label: "11. Delivery Intelligence", page: "delivery-intelligence", email: "deliveryops@dgi-demo.edu" },
  { id: "w7", label: "12–13. Executive BI", page: "business-intelligence", email: "analyst@dgi-demo.edu" },
];

const ROLE_TO_DEMO_EMAIL = {
  student: "student@dgi-demo.edu",
  restaurant_operator: "operator@dgi-demo.edu",
  campus_admin: "campusadmin@dgi-demo.edu",
  delivery_ops_viewer: "deliveryops@dgi-demo.edu",
  business_analyst: "analyst@dgi-demo.edu",
  platform_admin: "platformadmin@dgi-demo.edu",
};

function App() {
  const [page, setPage] = useState("landing");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [session, setSession] = useState(() => loadSession());
  const [campuses, setCampuses] = useState([]);
  const [activeCampusId, setActiveCampusId] = useState("CMP-DGI-001");
  const [mapData, setMapData] = useState(null);
  const [forecastData, setForecastData] = useState(null);
  const [insightsData, setInsightsData] = useState(null);
  const [reports, setReports] = useState([]);
  const [scenario, setScenario] = useState("exam_week");
  const [horizon, setHorizon] = useState("hourly");
  const [loading, setLoading] = useState(true);
  const [statusMsg, setStatusMsg] = useState("");
  const [errMsg, setErrMsg] = useState("");

  const user = session?.user || null;
  const activeCampus = campuses.find((c) => c.id === activeCampusId) || campuses[0] || null;

  async function loadCampuses() {
    const res = await apiFetch("/api/v1/campuses", { skipAuth: true });
    const list = res.campuses || [];
    setCampuses(list);
    if (list.length && !list.some((c) => c.id === activeCampusId)) {
      setActiveCampusId(list[0].id);
      return list[0].id;
    }
    return activeCampusId || list[0]?.id || "CMP-DGI-001";
  }

  async function loadCampusData(cid, nextScenario = scenario, nextHorizon = horizon) {
    if (!cid) return;
    setErrMsg("");
    try {
      const [m, f, ins, rpt] = await Promise.all([
        apiFetch(`/api/v1/campuses/${cid}/map`, { skipAuth: true }),
        apiFetch(`/api/v1/demand/forecasts?campus_id=${cid}&scenario=${nextScenario}&horizon_type=${nextHorizon}`, {
          skipAuth: true,
        }),
        apiFetch(`/api/v1/demand/insights?campus_id=${cid}&scenario=${nextScenario}`, { skipAuth: true }),
        apiFetch(`/api/v1/reports?campus_id=${cid}`, { skipAuth: true }),
      ]);
      setMapData(m);
      setForecastData(f);
      setInsightsData(ins);
      setReports(rpt.reports || []);
    } catch (err) {
      setErrMsg(err.message);
    }
  }

  async function refreshAll() {
    const cid = await loadCampuses();
    await loadCampusData(cid, scenario, horizon);
  }

  useEffect(() => {
    (async () => {
      setLoading(true);
      try {
        const cid = await loadCampuses();
        await loadCampusData(cid, scenario, horizon);
      } catch (err) {
        setErrMsg(err.message);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  async function handleDemoLogin(email) {
    setErrMsg("");
    try {
      const nextSession = await apiFetch("/api/v1/auth/login", {
        method: "POST",
        body: { email, password: "CampusOSDemo#2026" },
        skipAuth: true,
      });
      saveSession(nextSession);
      setSession(nextSession);
      setStatusMsg(`Signed in as ${nextSession.user.full_name} (${nextSession.user.role})`);
      if (nextSession.user.campus_id && nextSession.user.campus_id !== activeCampusId) {
        setActiveCampusId(nextSession.user.campus_id);
        await loadCampusData(nextSession.user.campus_id, scenario, horizon);
      }
      return nextSession;
    } catch (err) {
      setErrMsg(err.message);
      return null;
    }
  }

  async function handleLogout() {
    if (session?.refresh_token) {
      try {
        await apiFetch("/api/v1/auth/logout", {
          method: "POST",
          body: { refresh_token: session.refresh_token },
          skipAuth: true,
        });
      } catch {
        // Ignore logout network errors
      }
    }
    saveSession(null);
    setSession(null);
    setStatusMsg("Viewing in Public Judge Mode (no login required).");
  }

  function navigate(targetPage) {
    setPage(targetPage);
    setDrawerOpen(false);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function runWalkthroughStep(step) {
    if (step.email && user?.email !== step.email) {
      await handleDemoLogin(step.email);
    }
    const nextScen = step.scenario || scenario;
    if (step.scenario && step.scenario !== scenario) {
      setScenario(step.scenario);
      await loadCampusData(activeCampusId, nextScen, horizon);
    }
    navigate(step.page);
  }

  async function handleSelectCampus(cid) {
    setActiveCampusId(cid);
    await loadCampusData(cid, scenario, horizon);
  }

  async function handleChangeScenario(nextScenario) {
    setScenario(nextScenario);
    await loadCampusData(activeCampusId, nextScenario, horizon);
  }

  async function handleReloadForecasts(nextScenario, nextHorizon) {
    setScenario(nextScenario);
    setHorizon(nextHorizon);
    await loadCampusData(activeCampusId, nextScenario, nextHorizon);
  }

  const currentNavMeta = NAV_GROUPS.flatMap((g) => g.items).find((i) => i.id === page);
  const missingRoleAccess =
    currentNavMeta?.roles && (!user || !currentNavMeta.roles.includes(user.role));

  function renderRoleGateBanner(requiredRoles) {
    const suggestedRole = requiredRoles[0];
    const demoEmail = ROLE_TO_DEMO_EMAIL[suggestedRole] || "platformadmin@dgi-demo.edu";
    return html`
      <div class="card" style=${{ marginBottom: "16px", borderColor: "#fdba74", background: "#fff9f3" }}>
        <div class="card-header" style=${{ marginBottom: 0 }}>
          <div>
            <h3 class="card-title">Demo Role Preview (${suggestedRole.replaceAll("_", " ")})</h3>
            <p class="card-subtitle">
              This console enforces RBAC on the backend API. Click once to switch into the seeded demo role (${demoEmail}) without typing credentials.
            </p>
          </div>
          <button class="btn btn-primary btn-sm" onClick=${() => handleDemoLogin(demoEmail)}>
            1-Click Enter Demo Role
          </button>
        </div>
      </div>
    `;
  }

  function renderPage() {
    if (loading && !mapData) {
      return html`<div class="card">Loading campus intelligence telemetry…</div>`;
    }
    switch (page) {
      case "landing":
        return html`<${LandingPage}
          onNavigate=${navigate}
          onDemoLogin=${async (email) => {
            const s = await handleDemoLogin(email);
            if (s) {
              const target =
                s.user.role === "restaurant_operator"
                  ? "restaurant-dashboard"
                  : s.user.role === "business_analyst"
                  ? "business-intelligence"
                  : s.user.role === "campus_admin"
                  ? "campus-admin"
                  : s.user.role === "delivery_ops_viewer"
                  ? "delivery-intelligence"
                  : s.user.role === "platform_admin"
                  ? "user-management"
                  : "student-dashboard";
              navigate(target);
            }
          }}
          campuses=${campuses}
          activeCampus=${activeCampus}
        />`;
      case "auth":
        return html`<${AuthPage}
          campuses=${campuses}
          onAuthenticated=${(s) => {
            setSession(s);
            setStatusMsg(`Signed in as ${s.user.full_name}`);
            navigate("student-dashboard");
          }}
          onDemoLogin=${async (email) => {
            const s = await handleDemoLogin(email);
            if (s) navigate("student-dashboard");
          }}
        />`;
      case "campus-onboarding":
        return html`
          ${missingRoleAccess && renderRoleGateBanner(currentNavMeta.roles)}
          <${CampusOnboardingPage}
            campuses=${campuses}
            activeCampusId=${activeCampusId}
            onSelectCampus=${handleSelectCampus}
            onRefreshCampuses=${loadCampuses}
            user=${user}
          />
        `;
      case "student-dashboard":
        return html`<${StudentDashboardPage}
          mapData=${mapData}
          forecastData=${forecastData}
          reports=${reports}
          insightsData=${insightsData}
          onNavigate=${navigate}
        />`;
      case "campus-twin":
        return html`<${CampusTwinPage}
          mapData=${mapData}
          activeCampusId=${activeCampusId}
          onRefreshMap=${() => loadCampusData(activeCampusId, scenario, horizon)}
          user=${user}
        />`;
      case "demand-heatmap":
        return html`<${DemandHeatmapPage}
          forecastData=${forecastData}
          scenario=${scenario}
          onChangeScenario=${handleChangeScenario}
        />`;
      case "hunger-forecast":
        return html`<${HungerForecastPage}
          activeCampusId=${activeCampusId}
          forecastData=${forecastData}
          insightsData=${insightsData}
          scenario=${scenario}
          horizon=${horizon}
          onChangeScenario=${handleChangeScenario}
          onChangeHorizon=${(h) => handleReloadForecasts(scenario, h)}
          onReloadForecasts=${handleReloadForecasts}
        />`;
      case "restaurant-dashboard":
        return html`
          ${missingRoleAccess && renderRoleGateBanner(currentNavMeta.roles)}
          <${RestaurantDashboardPage}
            activeCampusId=${activeCampusId}
            mapData=${mapData}
            forecastData=${forecastData}
            reports=${reports}
            user=${user}
            onRefreshAll=${refreshAll}
            onNavigate=${navigate}
          />
        `;
      case "restaurant-capacity":
        return html`
          ${missingRoleAccess && renderRoleGateBanner(currentNavMeta.roles)}
          <${RestaurantCapacityPage}
            mapData=${mapData}
            forecastData=${forecastData}
            onRefreshAll=${refreshAll}
          />
        `;
      case "delivery-intelligence":
        return html`<${DeliveryIntelligencePage}
          activeCampusId=${activeCampusId}
          mapData=${mapData}
          onRefreshAll=${refreshAll}
        />`;
      case "availability-reports":
        return html`<${AvailabilityReportsPage}
          activeCampusId=${activeCampusId}
          mapData=${mapData}
          reports=${reports}
          user=${user}
          onRefreshAll=${refreshAll}
        />`;
      case "mess-availability":
        return html`<${MessAvailabilityPage}
          activeCampusId=${activeCampusId}
          mapData=${mapData}
          reports=${reports}
          user=${user}
          onRefreshAll=${refreshAll}
        />`;
      case "events-calendar":
        return html`<${EventsCalendarPage}
          activeCampusId=${activeCampusId}
          mapData=${mapData}
          onRefreshAll=${refreshAll}
        />`;
      case "trust-verification":
        return html`<${TrustVerificationPage}
          activeCampusId=${activeCampusId}
          mapData=${mapData}
          user=${user}
          onRefreshAll=${refreshAll}
        />`;
      case "business-intelligence":
        return html`
          ${missingRoleAccess && renderRoleGateBanner(currentNavMeta.roles)}
          <${BusinessIntelligencePage} campuses=${campuses} user=${user} />
        `;
      case "campus-admin":
        return html`
          ${missingRoleAccess && renderRoleGateBanner(currentNavMeta.roles)}
          <${CampusAdminPage}
            activeCampusId=${activeCampusId}
            mapData=${mapData}
            user=${user}
            onRefreshAll=${refreshAll}
          />
        `;
      case "user-management":
        return html`
          ${missingRoleAccess && renderRoleGateBanner(currentNavMeta.roles)}
          <${UserManagementPage} user=${user} />
        `;
      case "settings-health":
        return html`<${SettingsHealthPage} />`;
      default:
        return html`<${LandingPage} onNavigate=${navigate} onDemoLogin=${handleDemoLogin} campuses=${campuses} activeCampus=${activeCampus} />`;
    }
  }

  return html`
    <div class="app-shell">
      <div class="mobile-backdrop ${drawerOpen ? "open" : ""}" onClick=${() => setDrawerOpen(false)}></div>
      <aside class="sidebar ${drawerOpen ? "open" : ""}">
        <div class="brand-block">
          <div class="brand-mark">C</div>
          <div>
            <div class="brand-title">Swiggy CampusOS</div>
            <div class="brand-sub">Food Intelligence Network</div>
          </div>
        </div>

        ${NAV_GROUPS.map(
          (grp) => html`
            <div key=${grp.section}>
              <div class="nav-section">${grp.section}</div>
              ${grp.items.map(
                (item) => html`
                  <button
                    key=${item.id}
                    class="nav-item ${page === item.id ? "active" : ""}"
                    onClick=${() => navigate(item.id)}
                  >
                    <span>${item.label}</span>
                  </button>
                `
              )}
            </div>
          `
        )}

        <div class="sidebar-footer">
          <div style=${{ fontSize: "12px", color: "#d1d5db" }}>
            ${user
              ? html`<div><strong>${user.full_name}</strong><div style=${{ color: "#9ca3af", fontSize: "11px" }}>${user.role}</div></div>`
              : html`<div><strong>Public Judge Preview</strong><div style=${{ color: "#9ca3af", fontSize: "11px" }}>No login required to browse</div></div>`}
          </div>
          ${user
            ? html`<button class="btn btn-secondary btn-sm" onClick=${handleLogout}>Sign Out to Public Mode</button>`
            : html`<button class="btn btn-primary btn-sm" onClick=${() => navigate("auth")}>Switch Demo Role</button>`}
        </div>
      </aside>

      <div class="main-area">
        <header class="topbar">
          <div class="topbar-left">
            <button class="menu-toggle" aria-label="Toggle menu" onClick=${() => setDrawerOpen(!drawerOpen)}>☰ Menu</button>
            <strong>${currentNavMeta?.label || "Swiggy CampusOS"}</strong>
            <${DemoBadge} text="DEMO DATA · PUBLIC PREVIEW" />
          </div>
          <div class="topbar-right">
            <select
              aria-label="Active campus"
              value=${activeCampusId}
              onChange=${(e) => handleSelectCampus(e.target.value)}
            >
              ${campuses.map((c) => html`<option value=${c.id}>${c.short_name}</option>`)}
            </select>
            ${user
              ? html`<span class="badge badge-info">${user.role}</span>`
              : html`<button class="btn btn-secondary btn-sm" onClick=${() => handleDemoLogin("student@dgi-demo.edu")}>Quick Student Mode</button>`}
          </div>
        </header>

        <div class="walkthrough-bar">
          <span class="walkthrough-label">Judge Walkthrough:</span>
          ${WALKTHROUGH_STEPS.map(
            (st) => html`
              <button
                key=${st.id}
                class="walk-pill ${page === st.page ? "active" : ""}"
                onClick=${() => runWalkthroughStep(st)}
              >
                ${st.label}
              </button>
            `
          )}
        </div>

        <main class="page-content">
          ${statusMsg && html`<div class="alert-banner info" style=${{ marginBottom: "12px" }}>${statusMsg}</div>`}
          ${errMsg && html`<div class="alert-banner error" style=${{ marginBottom: "12px" }}>${errMsg}</div>`}
          ${renderPage()}
        </main>
      </div>
    </div>
  `;
}

window.ReactDOM.createRoot(document.getElementById("root")).render(html`<${App} />`);
