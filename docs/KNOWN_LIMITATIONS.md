# Swiggy CampusOS — Known Limitations & Scope Boundaries

1. **Synthetic Demonstration Data**: All seeded campus entities (Dronacharya Group of Institutions pilot twin, North Park comparison campus), demand observations, forecasts, delivery handover friction numbers, and executive BI KPIs are explicitly labeled `DEMO DATA` or `SIMULATED`.
2. **Unverified Geospatial Layout**: Initial DGI Greater Noida boundary polygons, building coordinates, gate locations, and sample outlets are illustrative anchors pending physical verification by an authorized campus administrator.
3. **No Official Swiggy Live Integration**: This is an independent student-built concept. It is not connected to live Swiggy ordering, partner POS, rider GPS, or corporate analytics systems.
4. **Baseline Analytical Forecasting**: Demand forecasting uses transparent temporal curves combined with Scikit-learn Ridge regression over synthetic observations; real production accuracy requires authorized multi-month campus order history and external weather/event validation.
5. **Local SQLite Default**: Defaults to SQLite (`backend/data/campusos.db`) for zero-friction evaluation. Production deployments should configure PostgreSQL (`CAMPUSOS_DATABASE_URL`), a managed secrets vault for `CAMPUSOS_JWT_SECRET`, and HTTPS reverse proxying.
6. **Frontend Delivery without Bundler**: Due to `npm` not being present in the host environment, the React 18 + HTM + Leaflet + Chart.js frontend uses vendored browser UMD bundles in `frontend/vendor/` rather than a Vite/TypeScript build pipeline.
