# CampusOS — Campus Food Intelligence Network

> *"Don't just deliver food to campuses. Understand how an entire campus eats, moves and demands food."*

**CampusOS** (built as **Swiggy CampusOS** for *Swiggy Food for Thought 2.0*) is a full-stack, multi-tenant Campus Food Intelligence Network that models gated residential college campuses as measurable, forecastable, and coordinated food ecosystems.

> **Disclaimer:** CampusOS is an independent student-built concept prototype anchored on a sample twin of **Dronacharya Group of Institutions (DGI), Greater Noida** (plus a second comparison campus). All seeded campuses, demand observations, forecasts, delivery handover metrics, and BI KPIs use clearly labeled synthetic `DEMO DATA` until authorized campus administrations and restaurant partners verify live feeds. It is not an official Swiggy product, endorsement, or live integration.

---

## Live Links & Demo Assets

- **Live Public Prototype:** [https://campusos-web-production-87fff08c.up.railway.app/](https://campusos-web-production-87fff08c.up.railway.app/) *(Public Judge Preview — no login required)*
- **Interactive API Docs (Swagger / OpenAPI 3.1):** [https://campusos-web-production-87fff08c.up.railway.app/docs](https://campusos-web-production-87fff08c.up.railway.app/docs)
- **System Health Check:** [https://campusos-web-production-87fff08c.up.railway.app/api/v1/system/health](https://campusos-web-production-87fff08c.up.railway.app/api/v1/system/health)
- **Product Walkthrough Video (`1080p`, 2m 46s):** [`Swiggy_CampusOS_Walkthrough.mp4`](Swiggy_CampusOS_Walkthrough.mp4)
- **Five-Slide Business Case Draft:** [`docs/FIVE_SLIDE_PRESENTATION.md`](docs/FIVE_SLIDE_PRESENTATION.md)

---

## Problem Statement

Indian college campuses concentrate 2,000–10,000+ students behind gated security perimeters with synchronized class breaks, hostel curfews, mess schedules, and examination sprints—yet traditional food delivery treats them like ordinary street addresses:

1. **Demand Blindness:** Nearby kitchens and campus canteens get blindsided by sudden hostel, exam-week, and event-driven demand spikes.
2. **Last-Meter Gate Friction:** Delivery riders lose valuable minutes at restricted campus gates and unmapped handover bays, increasing handover wait times and failed deliveries.
3. **Unverified Availability:** Students deal with surprise outlet closures, long mess queues, and stockouts without reliable ground-truth visibility.

---

## Key Features (3 Synchronized Pillars)

1. **Campus Twin (`See the Campus`)**
   - Interactive Leaflet + GeoJSON map with 7 toggleable layers (`Boundary`, `Campus Zones`, `Demand Hotspots`, `Buildings & Hostels`, `Gates & Access`, `Food Outlets`, `Delivery Coverage`).
   - Clickable **Spatial Inspector** displaying outlet prep SLAs, kitchen load, zone pressure, gate curfew rules, and active access restrictions.
   - Student correction workflow routed to Campus Admin verification.

2. **Hunger Forecast Engine (`Predict Demand`)**
   - Zone- and food-category demand forecasting across 3 horizons (`Hourly 24h`, `Daily 7d`, `Weekly 4w`) and 6 scenarios (`baseline`, `normal_weekday`, `exam_week`, `festival_day`, `late_night_study`, `high_attendance_event`).
   - Combines cyclical temporal curves and Scikit-learn `Ridge` regression with transparent backtest evaluation (`MAE`, `RMSE`, `MAPE %`, and `±25%` tolerance band coverage).
   - **AI Guardrail:** Numerical forecasts are computed deterministically by Python analytics—an optional LLM adapter summarizes only verified backend metrics and falls back cleanly to `deterministic-local-fallback` without external API keys.

3. **Demand Exchange & Operations (`Coordinate Supply`)**
   - **Restaurant Dashboard & Prep Capacity Control:** Outlet operators publish confirmed item availability and adjust hourly prep capacity (`max_orders_per_hour`, `current_prep_minutes`), dynamically recalculating zone supply-demand deficits and operational alerts.
   - **Availability Reporting & Moderation:** Crowd-sourced student/mess reports with 30-minute duplicate detection, abuse scoring, TTL auto-expiration, and admin/operator moderation (`Verify`, `Dispute`, `Reject`).
   - **Delivery Intelligence:** Handover bay mapping, navigation friction scores, evening gate access rules, and simulated handover issue logging/resolution.
   - **Executive BI & Governance:** Multi-campus KPI dashboard with CSV export, Events & Academic Calendar multipliers, Trust Verification ledger, 6-role RBAC user management, and immutable audit logs.

---

## Screenshots

| Product Vision (Public Judge Preview) | Interactive Campus Twin Map |
| :---: | :---: |
| ![Product Vision](docs/screenshots/product-vision.png) | ![Campus Twin Map](docs/screenshots/campus-twin.png) |

| Hunger Forecast Engine | Swiggy BI Executive Dashboard |
| :---: | :---: |
| ![Hunger Forecast](docs/screenshots/hunger-forecast.png) | ![Executive BI](docs/screenshots/executive-bi.png) |

---

## Architecture

```text
Browser SPA (React 18 + HTM + Leaflet + Chart.js, mobile-responsive)
        │  Same-origin JSON + JWT Bearer Auth (Public Judge Preview supported)
        ▼
FastAPI Backend (46 REST endpoints, GZip + security headers, /docs OpenAPI)
        │
        ├──► Campus Intelligence Engine (Pandas, NumPy, Scikit-learn Ridge)
        ├──► AI Insight Service (Provider-independent + deterministic fallback)
        └──► SQLAlchemy 2.x + Alembic (28 normalized tables · SQLite / PostgreSQL)
```

For full technical details, see:
- [`docs/ARCHITECTURE_CAMPUSOS.md`](docs/ARCHITECTURE_CAMPUSOS.md)
- [`docs/DATABASE_DOCUMENTATION.md`](docs/DATABASE_DOCUMENTATION.md)
- [`docs/API_DOCUMENTATION.md`](docs/API_DOCUMENTATION.md)

---

## Technology Stack

- **Backend:** Python 3.11+ (tested on 3.14), FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.x, Alembic
- **Data Science & ML:** Pandas, NumPy, Scikit-learn (`Ridge` regression + holdout evaluation)
- **Authentication & Security:** `hashlib.scrypt` password hashing, HS256 JWT (`PyJWT`), SHA-256 rotating refresh tokens, 6-role tenant-isolated RBAC, immutable audit trail
- **Frontend:** Vanilla ES Modules with vendored React 18, HTM, Leaflet, and Chart.js UMD bundles (zero frontend build step required)
- **Database:** SQLite (zero-config local default) or PostgreSQL (`CAMPUSOS_DATABASE_URL`)
- **Deployment:** Docker, Docker Compose, Railway (`railway.json`)

---

## Installation & Local Setup

### Prerequisites
- **Python 3.11+**
- Optional: **Docker & Docker Compose** or **PostgreSQL 15+**

### 1. Run Locally (Python)

```bash
# Clone the repository
git clone https://github.com/akshitmehta0305-coder/CampusOS.git
cd CampusOS

# Create and activate a virtual environment
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

# Install backend dependencies
pip install -r backend/requirements.txt

# Configure environment variables (optional; defaults work out of the box)
cp .env.example .env

# Run database migrations
alembic -c backend/alembic.ini upgrade head

# Start the server
PYTHONPATH=backend uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend
```

Open **http://127.0.0.1:8000/** for the full 18-screen web application and **http://127.0.0.1:8000/docs** for interactive Swagger API documentation.

### 2. Run with Docker Compose

```bash
docker compose up --build
```

---

## Usage & Demo Credentials

The app opens in **Public Judge Preview** mode so visitors can browse maps, forecasts, delivery intelligence, and health diagnostics immediately without signing in. You can also use the top **Judge Walkthrough** bar for 1-click persona switching, or sign in manually using the seeded demo accounts (shared password: `CampusOSDemo#2026`):

| Role | Email | Capabilities |
|---|---|---|
| **Student** | `student@dgi-demo.edu` | Explore Campus Twin, forecasts, and submit availability reports |
| **Restaurant Operator** | `operator@dgi-demo.edu` | Manage owned outlet availability, prep SLA, and capacity |
| **Campus Admin** | `campusadmin@dgi-demo.edu` | Map zones/buildings/gates, moderate reports, schedule events |
| **Delivery Operations** | `deliveryops@dgi-demo.edu` | Inspect gate friction, handover bays, and log delivery issues |
| **Business Analyst** | `analyst@dgi-demo.edu` | View multi-campus Executive BI KPIs and export CSV reports |
| **Platform Admin** | `platformadmin@dgi-demo.edu` | Full multi-campus governance, RBAC roles, and audit trail |

### Running Automated Tests

```bash
PYTHONPATH=backend pytest backend/tests -p no:cacheprovider -v
```

---

## Folder Structure

```text
CampusOS/
├── backend/
│   ├── alembic/                  # Alembic migration environment & initial schema
│   ├── app/
│   │   ├── api/deps.py           # Auth, RBAC permissions, tenant guards, audit helper
│   │   ├── core/                 # Settings & scrypt/JWT security utilities
│   │   ├── db/session.py         # SQLAlchemy engine & session management
│   │   ├── models/               # 28 normalized ORM models across 5 domain modules
│   │   ├── routers/              # 9 FastAPI routers (46 REST endpoints)
│   │   ├── schemas/              # Pydantic request/response schemas
│   │   └── services/             # Intelligence engine, Ridge forecast, AI & seeding
│   ├── tests/                    # End-to-end API, RBAC, and workflow pytest suite
│   ├── alembic.ini
│   └── requirements.txt
├── frontend/
│   ├── index.html                # SPA shell
│   ├── styles.css                # Responsive desktop + mobile drawer styles
│   ├── src/
│   │   ├── App.js                # Root shell, navigation, Judge Walkthrough bar
│   │   ├── api.js                # Fetch client with automatic JWT refresh rotation
│   │   ├── components/           # Leaflet CampusMap & Chart.js ChartCanvas
│   │   └── pages/                # 18 screen modules across 4 domain bundles
│   └── vendor/                   # Vendored React 18, HTM, Leaflet, Chart.js UMD
├── docs/                         # Architecture, API, DB, demo script & screenshots
├── .env.example                  # Safe environment configuration template
├── Dockerfile                    # Production container definition
├── docker-compose.yml            # Local Postgres + CampusOS stack
├── railway.json                  # Railway deployment config & health check
├── CONTRIBUTING.md
├── LICENSE                       # MIT License
└── Swiggy_CampusOS_Walkthrough.mp4
```

---

## Future Roadmap

See [`docs/PILOT_RESEARCH_VALIDATION_PLAN.md`](docs/PILOT_RESEARCH_VALIDATION_PLAN.md) and [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) for the full 8-week validation plan:
1. **Weeks 1–2:** Ground-truth campus boundary, hostel, and gate curfew verification with Campus Administration (`>= 95%` verified entity coverage).
2. **Weeks 3–4:** Consented student & outlet operator reporting trial to benchmark moderation SLA and duplicate suppression.
3. **Weeks 5–6:** Shadow-mode demand forecasting alongside partner outlets (`>= 75%` holdout band coverage gate).
4. **Weeks 7–8:** Standardized gate handover bay trial with Delivery Operations and migration to managed PostgreSQL + secrets vault for multi-campus rollout.

---

## License

This project is licensed under the **MIT License** — see [`LICENSE`](LICENSE) for details.
