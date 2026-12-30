# Swiggy CampusOS — Investor & Competition Demo Script

> **Opening Disclosure:** State clearly that Swiggy CampusOS is an independent student-built concept prototype for Dronacharya Group of Institutions (Greater Noida) and uses clearly labeled synthetic `DEMO DATA`. It is not officially owned, endorsed, or operated by Swiggy.

## Signature 13-Step Interactive Walkthrough (`http://127.0.0.1:8000/`)

1. **Product Vision (`Product Vision`)**: Introduce the core thesis — *"Don't just deliver food to campuses. Understand how an entire campus eats, moves and demands food."* Point out the three pillars: Campus Twin, Hunger Forecast, and Demand Exchange.
2. **Student Enters Campus Dashboard (`Student Dashboard`)**: Click **1–3. Student explores Campus Twin** in the Signature Demo Walkthrough bar (auto-signs in as `Aarav Sharma (Demo Student)`).
3. **Campus Twin Inspection (`Campus Twin Map`)**: Toggle map layers (`Boundary`, `Demand Hotspots`, `Gates & Access`, `Delivery Coverage`). Click **Hostel Perimeter Gate 2** and **Midnight Chai & Maggi Hub** to inspect prep time, capacity, and gate restrictions.
4. **Student Reports Availability Issue (`4. Student Reports Issue`)**: Submit a live report on `Midnight Chai & Maggi Hub` (e.g., *"Cheese Maggi delayed 25m during exam study rush"*). Note the duplicate-check & TTL expiration metadata.
5. **Verification Workflow (`5. Admin Verifies Report`)**: Auto-switches to `Dr. R. Kapoor (Demo Campus Admin)`. Click **Verify** on the pending student report and show how verified facts separate from unconfirmed reports.
6. **Hunger Forecast & Supply Gap (`6–7. Hunger Forecast & Supply Gap`)**: Inspect the `exam_week` scenario Hourly forecast chart, MAE/RMSE/MAPE evaluation metrics, and the **Structured Intelligence Insights** showing the Hostel Cluster late-night supply deficit + deterministic AI summary.
7. **Demand Exchange & Capacity Update (`8–10. Operator Updates Capacity`)**: Auto-switches to `Meera Verma (Demo Outlet Operator)`. Increase `Midnight Chai & Maggi Hub` `max_orders_per_hour` from `32` to `75` and reduce prep time to `14` minutes. Click **Update Capacity & Re-Sync Forecast**.
8. **Live Synchronization**: Return briefly to **Hunger Forecast** or **Demand Heatmap** to show the Hostel zone supply-demand gap updated dynamically.
9. **Delivery Intelligence (`11. Delivery Access Restriction`)**: Auto-switches to `Vikram Singh (Demo Delivery Ops)`. Inspect Gate 2 evening handover restrictions, navigation friction score, and simulated failed handover analytics.
10. **Executive Business Intelligence (`12–13. Executive BI Impact`)**: Auto-switches to `Neha Kulkarni (Demo BI Analyst)`. Show multi-campus KPIs, capacity utilization, trend chart, `DEMO DATA` banners, and CSV export.
