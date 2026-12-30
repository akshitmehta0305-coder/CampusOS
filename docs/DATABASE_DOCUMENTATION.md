# Swiggy CampusOS — Database Schema Documentation

Managed via SQLAlchemy ORM (`backend/app/models/`) and Alembic (`backend/alembic/versions/40388a0326eb_initial_campusos_schema.py`).

## Normalized Tables (27 Core Entities)

### Identity, RBAC & Auditing
1. `roles` — 6 platform roles and permission JSON sets.
2. `users` — Accounts with `password_hash`, `password_salt`, `role_id`, `campus_id`, `is_verified`, `data_retention_until`.
3. `user_sessions` — Rotating refresh token SHA-256 hashes, `expires_at`, `revoked_at`.
4. `audit_logs` — Immutable actor/action/resource/campus audit trail (`ix_audit_campus_created`).

### Geospatial Campus Twin
5. `campuses` — Multi-campus tenant registry with center coordinates, verification status, and `is_demo_data` flag.
6. `campus_boundaries` — GeoJSON perimeter polygons and source verification labels.
7. `campus_zones` — Campus micro-zones (`hostel_cluster`, `academic_core`, `mess_hub`, `gate_corridor`, `commercial_fringe`) with unique `(campus_id, code)`.
8. `campus_buildings` — Hostels, academic blocks, mess halls, libraries with floors, capacity estimates, and coordinates.
9. `campus_gates` — Campus entry points with vehicle/handover flags and `accessibility_status`.
10. `campus_access_rules` — Time-windowed gate/zone restrictions (`handover_only`, `security_check`, `curfew`, `vehicle_ban`, `exam_lockdown`).

### Restaurant Supply & Demand Exchange
11. `food_categories` — Normalized meal categories (`north-indian-meals`, `south-indian`, `quick-snacks-momos`, `mess-thali`, `healthy-bowls`, `late-night-comfort`).
12. `restaurants` — Campus/partner outlets with delivery radius GeoJSON, operating status, and verification status.
13. `restaurant_users` — Ownership/operator mapping enforcing outlet-level write isolation.
14. `restaurant_operating_hours` — Per-day open/close windows (`ix_restaurant_hours_day`).
15. `restaurant_capacity` — Real-time kitchen capacity (`max_orders_per_hour`, `active_orders_per_hour`, `current_prep_minutes`, `kitchen_load_pct`, `capacity_status`).
16. `restaurant_availability` — Category/item availability distinguished by `source_type` (`restaurant_confirmed`, `student_reported`, `simulated`).

### Intelligence, Forecasting, Reporting & Events
17. `campus_food_reports` — Student availability/mess/correction reports with `duplicate_group_key`, `abuse_score`, `moderation_status`, and `expires_at`.
18. `food_report_verifications` — Verification decisions (`confirm`, `dispute`, `reject`, `resolve`) with verifier role and notes.
19. `demand_observations` — Timestamped demand and supply observations with weather, exam, and event flags.
20. `demand_forecasts` — Zone/category forecasts across scenarios and horizons with confidence, freshness, explanation, and limitations.
21. `forecast_evaluations` — Backtest MAE, RMSE, MAPE %, and tolerance coverage metrics.
22. `campus_events` — Admin-entered exam, festival, sports, cultural, or gathering schedules with `demand_multiplier`.
23. `academic_calendar` — Academic phase windows with `late_night_demand_factor`.

### Delivery, Alerts, Trust & BI
24. `delivery_zones` — Handover points, navigation friction scores, avg handover wait, and failed handover rates.
25. `delivery_issues` — Gate/handover friction issue logs linked to zones and gates.
26. `operational_alerts` — Structured supply-gap and delivery-friction alerts with `truth_label` (`observed`, `forecast`, `simulated`).
27. `trust_verifications` — Entity trust registry tracking freshness hours, reliability score, and operator/admin verification.
28. `analytics_snapshots` — Daily campus-level aggregated KPIs with `is_demo_data` flag.
