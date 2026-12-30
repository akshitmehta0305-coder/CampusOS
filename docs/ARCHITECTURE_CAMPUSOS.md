# Swiggy CampusOS — System Architecture

## 1. High-Level Architecture
Swiggy CampusOS connects three core pillars through a unified **Campus Intelligence Engine**:
1. **CAMPUS TWIN** — Geospatial campus representation (boundaries, zones, buildings/hostels, gates, access rules, food outlets, coverage polygons, demand hotspots, trust indicators).
2. **HUNGER FORECAST** — Analytical demand forecasting combining temporal curves, zone population estimates, academic calendars, admin-entered events, weather context, and live outlet capacity.
3. **DEMAND EXCHANGE** — Two-sided operational coordination where restaurant partners publish preparation capacity, prep time, and availability, directly updating campus supply-demand deficits and operational alerts.

## 2. Stack Implementation
- **Backend API**: Python 3.14 + FastAPI + Pydantic v2 + SQLAlchemy 2.x + Alembic migrations (`backend/app/`).
- **Analytics & ML**: Pandas, NumPy, and Scikit-learn (`Ridge` regression over cyclical temporal + exam/event/weather features) with transparent scenario heuristics fallback (`backend/app/services/intelligence_engine.py`).
- **AI Explanation Layer**: Provider-independent adapter (`backend/app/services/ai_service.py`) with rate limiting, secret-free logging, and deterministic local synthesis fallback when no external AI key is configured.
- **Frontend SPA**: Componentized React 18 + HTM + Leaflet (OpenStreetMap tiles + GeoJSON vector overlays) + Chart.js (`frontend/`), served same-origin with security headers (`X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`).
- **Database**: Normalized 27-table schema supporting SQLite locally and PostgreSQL via `CAMPUSOS_DATABASE_URL`.

## 3. Campus Intelligence Engine Pipeline
1. `DataValidationService`: Checks duplicate report keys (`campus:target:type`), submission cadence abuse scores, and observation bounds.
2. `DataIngestionService`: Persists validated `DemandObservation` records.
3. `FeatureEngineeringService`: Extracts meal-window profiles, active event/exam multipliers, and live `RestaurantCapacity` headroom by zone.
4. `ForecastGenerationService`: Generates 24h hourly, 7d daily, and 4w weekly forecasts across 6 scenarios (`baseline`, `normal_weekday`, `exam_week`, `festival_day`, `late_night_study`, `high_attendance_event`) with confidence, freshness, and model limitations.
5. `ForecastEvaluationService`: Computes holdout MAE, RMSE, MAPE %, and ±25% tolerance coverage against observed rows.
6. `AlertAndInsightService`: Reconciles zone demand vs kitchen headroom and delivery friction into `OperationalAlert` records and structured insights (`observed`, `forecast`, `simulated`).

## 4. Security & Tenant Boundaries
- Passwords hashed with `hashlib.scrypt` (`n=16384, r=8, p=1`) and random 16-byte hex salts.
- Short-lived HS256 JWT access tokens paired with SHA-256 hashed rotating refresh tokens (`user_sessions`).
- 6-role RBAC (`student`, `restaurant_operator`, `campus_admin`, `delivery_ops_viewer`, `business_analyst`, `platform_admin`) enforced at FastAPI dependencies, including outlet ownership (`restaurant_users`) and campus tenant scoping (`assert_campus_tenant_access`).
- Legacy `campusone-ai-demo` files at repository root (`server.mjs`, `store.mjs`, `public/`) were preserved untouched to avoid disrupting unrelated processes.
