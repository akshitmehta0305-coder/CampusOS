# Swiggy CampusOS — REST API Documentation

Interactive OpenAPI 3.1 specification is served live at `/docs` and `/openapi.json`.

## Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Register a `student`, `restaurant_operator`, or `delivery_ops_viewer` account (blocks self-escalation to admin roles).
- `POST /api/v1/auth/login` — Authenticate with email/password; returns JWT access token + rotating refresh token (rate-limited per IP).
- `POST /api/v1/auth/refresh` — Rotate refresh token and issue fresh access token.
- `POST /api/v1/auth/logout` — Revoke refresh token session.
- `GET /api/v1/auth/me` — Return active authenticated user profile & role.

## Campus Twin (`/api/v1/campuses`)
- `GET /api/v1/campuses` — List registered campus tenants.
- `POST /api/v1/campuses` — Onboard new campus tenant (`campus_admin` / `platform_admin`).
- `GET /api/v1/campuses/{campus_id}` — Campus metadata.
- `GET /api/v1/campuses/{campus_id}/map` — Full Campus Twin GeoJSON/marker payload (boundaries, zones, buildings, gates, access rules, outlets, hotspots, recent reports).
- `GET /api/v1/campuses/{campus_id}/zones` & `POST .../zones` — List or create campus zones.
- `POST /api/v1/campuses/{campus_id}/buildings` — Map building/hostel block.
- `POST /api/v1/campuses/{campus_id}/gates` & `PATCH .../gates/{gate_id}` — Create or update gate accessibility.
- `POST /api/v1/campuses/{campus_id}/access-rules` — Add time-windowed delivery/gate restriction.

## Restaurants & Demand Exchange (`/api/v1/restaurants`)
- `GET /api/v1/restaurants` — List outlets (optional `campus_id`, `zone_id`, `mine=true`).
- `POST /api/v1/restaurants` — Register food outlet and initial capacity profile.
- `GET /api/v1/restaurants/{restaurant_id}` — Outlet details, capacity, availability, operating hours, and zone context.
- `PATCH /api/v1/restaurants/{restaurant_id}/availability` — Owner-checked availability confirmation.
- `PATCH /api/v1/restaurants/{restaurant_id}/capacity` — Owner-checked preparation capacity & prep-time update; dynamically re-syncs alerts and campus forecasts.

## Hunger Forecast Engine (`/api/v1/demand`)
- `GET /api/v1/demand/observations` & `POST /api/v1/demand/observations` — Query or ingest demand observations.
- `GET /api/v1/demand/heatmap` — Zone demand intensity vs kitchen headroom.
- `GET /api/v1/demand/forecasts` — Hourly/daily/weekly forecasts, actual-vs-predicted slice, category breakdown, and MAE/RMSE/MAPE evaluation.
- `POST /api/v1/demand/forecasts/generate` — Recompute and persist forecasts for a scenario/horizon.
- `GET /api/v1/demand/insights` — Structured intelligence insights + AI explanation (uses deterministic fallback if no API key).

## Availability Reporting (`/api/v1/reports`)
- `POST /api/v1/reports` — Submit availability, mess, access, or map correction report (duplicate detection + abuse scoring + TTL expiration).
- `GET /api/v1/reports` — List reports with auto-expiration of stale pending reports.
- `PATCH /api/v1/reports/{report_id}/verify` — Admin or owning operator verification (`confirm`, `dispute`, `reject`, `resolve`).

## Event & Exam Intelligence (`/api/v1/events`)
- `GET /api/v1/events` — List events, academic calendar, and 5-scenario impact comparison.
- `POST /api/v1/events`, `PATCH /api/v1/events/{event_id}`, `POST /api/v1/events/calendar` — Admin event and calendar scheduling.

## Delivery Intelligence (`/api/v1/delivery`)
- `GET /api/v1/delivery/zones` — Entry-point map, handover bays, gate statuses, and access rules.
- `POST /api/v1/delivery/issues` & `PATCH /api/v1/delivery/issues/{issue_id}` — Log or resolve simulated handover/gate friction issues.
- `GET /api/v1/delivery/analytics` — Friction scores, failed handover rates, and issue metrics.

## Business Intelligence, Trust & Admin (`/api/v1/analytics`, `/api/v1/trust`, `/api/v1/admin`, `/api/v1/system`)
- `GET /api/v1/analytics/overview`, `/campus`, `/restaurants`, `/operations` (supports `?export=csv`) — Role-restricted executive BI views (`business_analyst`, `campus_admin`, `platform_admin`).
- `GET /api/v1/trust` & `POST /api/v1/trust/verify` — Entity trust verification and freshness state.
- `GET /api/v1/admin/users`, `PATCH /api/v1/admin/users/{user_id}/role`, `GET /api/v1/admin/audit` — User governance and audit logs.
- `GET /api/v1/system/health` — System, database, AI fallback, and integration boundary health.
