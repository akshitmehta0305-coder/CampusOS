# Swiggy CampusOS — Pilot Research & Validation Plan (DGI Greater Noida)

## 1. Purpose & Ethical Grounding
Before any live campus rollout at **Dronacharya Group of Institutions (Greater Noida)** or expansion campuses, every assumption currently modeled with `DEMO DATA` must be empirically validated with explicit institutional consent.

## 2. Phase 1 — Campus Mapping & Ground-Truth Audit (Weeks 1–2)
- Partner with Campus Administration to verify official campus boundary polygons, hostel blocks, academic cores, mess halls, and gate handover rules.
- Replace all `sample_demo` coordinates and `unverified_sample` trust states via the Campus Administration workflow.

## 3. Phase 2 — Demand & Availability Signal Validation (Weeks 3–4)
- Conduct consented student & outlet operator interviews on meal-window bottlenecks (lunch breaks, exam study sprints, late-night hostel curfews).
- Measure availability report accuracy, duplicate suppression effectiveness, and average moderation turnaround time.

## 4. Phase 3 — Forecast & Capacity Shadow Pilot (Weeks 5–8)
- Run Hunger Forecast in shadow mode alongside participating partner outlets to evaluate real-world MAE, RMSE, and MAPE % across normal weekdays vs exam weeks.
- Measure whether early supply-gap alerts improve operator prep readiness and reduce order cancellation / wait times.

## 5. Phase 4 — Delivery Friction & Handover Trial (Weeks 7–8)
- Track actual handover duration and failed handover rates at Gate 1 and Gate 2 before and after publishing standardized gate access rules and handover waypoints.

## 6. Success Criteria for Graduation from Prototype to Live Pilot
- Verified campus map coverage >= 95% of active buildings, gates, and food outlets.
- Forecast tolerance coverage >= 75% on holdout campus weeks before operational automation.
- Zero unauthorized cross-tenant or student PII exposures across security audits.
