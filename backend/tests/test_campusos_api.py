"""Comprehensive API, RBAC, tenant isolation, forecast, and Signature Scenario tests."""


def _login(client, email: str, password: str = "CampusOSDemo#2026") -> dict:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_and_openapi_docs(test_client):
    res = test_client.get("/api/v1/system/health")
    assert res.status_code == 200
    data = res.json()
    assert data["product"] == "Swiggy CampusOS"
    assert data["ai_service"]["provider"] == "deterministic-local-fallback"
    assert data["demo_seed_enabled"] is True

    docs = test_client.get("/openapi.json")
    assert docs.status_code == 200
    assert "/api/v1/campuses/{campus_id}/map" in docs.json()["paths"]


def test_auth_register_refresh_logout_and_no_self_escalation(test_client):
    # Prevent self-escalation to platform_admin on public registration
    bad_reg = test_client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@dgi-demo.edu",
            "full_name": "Attacker",
            "password": "StrongPassword#123",
            "role": "platform_admin",
        },
    )
    assert bad_reg.status_code == 403

    # Valid student registration
    reg = test_client.post(
        "/api/v1/auth/register",
        json={
            "email": "newstudent@dgi-demo.edu",
            "full_name": "Priya Nair",
            "password": "StrongPassword#123",
            "role": "student",
            "campus_id": "CMP-DGI-001",
        },
    )
    assert reg.status_code == 201
    tokens = reg.json()
    assert tokens["user"]["role"] == "student"

    me = test_client.get("/api/v1/auth/me", headers=_auth_header(tokens["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "newstudent@dgi-demo.edu"

    # Refresh token rotation
    ref = test_client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert ref.status_code == 200
    new_tokens = ref.json()
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    # Old refresh token must now be revoked
    old_ref = test_client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert old_ref.status_code == 401

    # Logout revokes new refresh token
    out = test_client.post("/api/v1/auth/logout", json={"refresh_token": new_tokens["refresh_token"]})
    assert out.status_code == 200
    after_out = test_client.post("/api/v1/auth/refresh", json={"refresh_token": new_tokens["refresh_token"]})
    assert after_out.status_code == 401


def test_rbac_and_tenant_isolation(test_client):
    student_tok = _login(test_client, "student@dgi-demo.edu")["access_token"]
    operator_tok = _login(test_client, "operator@dgi-demo.edu")["access_token"]
    campus_admin_tok = _login(test_client, "campusadmin@dgi-demo.edu")["access_token"]

    # Student cannot read executive BI overview
    bi_denied = test_client.get("/api/v1/analytics/overview", headers=_auth_header(student_tok))
    assert bi_denied.status_code == 403

    # Student cannot modify campus gates
    gate_denied = test_client.patch(
        "/api/v1/campuses/CMP-DGI-001/gates/GAT-DGI-01",
        json={"accessibility_status": "closed"},
        headers=_auth_header(student_tok),
    )
    assert gate_denied.status_code == 403

    # Operator CANNOT update capacity of an outlet they do not own (RST-DGI-02 belongs to mess, not operator)
    opp_denied = test_client.patch(
        "/api/v1/restaurants/RST-DGI-02/capacity",
        json={"max_orders_per_hour": 200, "active_orders_per_hour": 10, "current_prep_minutes": 10},
        headers=_auth_header(operator_tok),
    )
    assert opp_denied.status_code == 403

    # Campus admin for CMP-DGI-001 cannot mutate second campus CMP-DEMO-002
    tenant_denied = test_client.post(
        "/api/v1/campuses/CMP-DEMO-002/zones",
        json={
            "code": "UNAUTH",
            "name": "Unauthorized Zone",
            "zone_type": "academic_core",
            "center_lat": 28.46,
            "center_lng": 77.50,
        },
        headers=_auth_header(campus_admin_tok),
    )
    assert tenant_denied.status_code == 403


def test_signature_demo_end_to_end_workflow(test_client):
    # 1-2. Student enters and views Campus Twin map for DGI
    student_tok = _login(test_client, "student@dgi-demo.edu")["access_token"]
    twin = test_client.get("/api/v1/campuses/CMP-DGI-001/map")
    assert twin.status_code == 200
    twin_data = twin.json()
    assert len(twin_data["zones"]) >= 5
    assert len(twin_data["restaurants"]) >= 5
    assert twin_data["campus"]["is_demo_data"] is True

    # 3-4. Student submits availability issue report
    rpt = test_client.post(
        "/api/v1/reports",
        json={
            "campus_id": "CMP-DGI-001",
            "zone_id": "ZON-DGI-HOSTEL",
            "restaurant_id": "RST-DGI-03",
            "report_type": "category_unavailable",
            "title": "Midnight Maggi counter out of cheese & long queue",
            "description": "Students waiting 25+ minutes at Hostel Gate 2 outlet during study sprint.",
            "reported_status": "limited",
            "ttl_hours": 6,
        },
        headers=_auth_header(student_tok),
    )
    assert rpt.status_code == 201
    report_id = rpt.json()["id"]

    # 5. Campus Admin verifies report
    campus_admin_tok = _login(test_client, "campusadmin@dgi-demo.edu")["access_token"]
    ver = test_client.patch(
        f"/api/v1/reports/{report_id}/verify",
        json={"decision": "confirm", "notes": "Confirmed via hostel desk check"},
        headers=_auth_header(campus_admin_tok),
    )
    assert ver.status_code == 200
    assert ver.json()["moderation_status"] == "verified"

    # 6-7. Hunger Forecast detects demand + supply gap & deterministic AI explains without API key
    fc = test_client.get("/api/v1/demand/forecasts?campus_id=CMP-DGI-001&scenario=exam_week&horizon_type=hourly")
    assert fc.status_code == 200
    fc_data = fc.json()
    assert fc_data["evaluation"]["mae"] >= 0
    assert len(fc_data["heatmap"]) >= 5

    insights = test_client.get("/api/v1/demand/insights?campus_id=CMP-DGI-001&scenario=exam_week")
    assert insights.status_code == 200
    assert insights.json()["ai_explanation"]["mode"] == "deterministic_fallback"

    # 8-10. Restaurant operator updates capacity on owned outlet RST-DGI-03; forecasts/alerts update
    operator_tok = _login(test_client, "operator@dgi-demo.edu")["access_token"]
    cap_up = test_client.patch(
        "/api/v1/restaurants/RST-DGI-03/capacity",
        json={
            "max_orders_per_hour": 75,
            "active_orders_per_hour": 28,
            "current_prep_minutes": 14,
            "staff_available": 6,
            "operating_status": "open",
            "notes": "Added 2 evening prep staff for exam sprint",
        },
        headers=_auth_header(operator_tok),
    )
    assert cap_up.status_code == 200
    assert cap_up.json()["restaurant"]["capacity"]["max_orders_per_hour"] == 75

    # 11. Delivery Intelligence shows access restriction & allows logging simulated issue
    deliv_tok = _login(test_client, "deliveryops@dgi-demo.edu")["access_token"]
    deliv_zones = test_client.get("/api/v1/delivery/zones?campus_id=CMP-DGI-001")
    assert deliv_zones.status_code == 200
    assert len(deliv_zones.json()["access_rules"]) >= 2

    d_issue = test_client.post(
        "/api/v1/delivery/issues",
        json={
            "campus_id": "CMP-DGI-001",
            "zone_id": "ZON-DGI-HOSTEL",
            "gate_id": "GAT-DGI-02",
            "issue_type": "handover_delay",
            "severity": "medium",
            "description": "Simulated evening handover queue of 8 minutes at Gate 2 security kiosk.",
            "failed_handover": False,
        },
        headers=_auth_header(deliv_tok),
    )
    assert d_issue.status_code == 201

    # 12-13. Business Analyst sees updated Executive BI overview & CSV export
    analyst_tok = _login(test_client, "analyst@dgi-demo.edu")["access_token"]
    bi = test_client.get("/api/v1/analytics/overview", headers=_auth_header(analyst_tok))
    assert bi.status_code == 200
    assert "DEMO DATA" in bi.json()["data_label"]
    assert bi.json()["kpis"]["active_campuses"] >= 2

    csv_res = test_client.get("/api/v1/analytics/operations?export=csv", headers=_auth_header(analyst_tok))
    assert csv_res.status_code == 200
    assert "alert_type" in csv_res.text


def test_events_trust_and_campus_onboarding(test_client):
    platform_tok = _login(test_client, "platformadmin@dgi-demo.edu")["access_token"]
    campus_admin_tok = _login(test_client, "campusadmin@dgi-demo.edu")["access_token"]

    # Create an event and verify scenario comparison
    ev = test_client.post(
        "/api/v1/events",
        json={
            "campus_id": "CMP-DGI-001",
            "zone_id": "ZON-DGI-ACAD",
            "title": "Inter-College Hackathon Food Window (Test)",
            "event_type": "gathering",
            "description": "24-hour hackathon at Academic Core",
            "starts_at": "2026-12-20T09:00:00Z",
            "ends_at": "2026-12-21T09:00:00Z",
            "expected_attendance": 900,
            "demand_multiplier": 1.5,
        },
        headers=_auth_header(campus_admin_tok),
    )
    assert ev.status_code == 201

    ev_list = test_client.get("/api/v1/events?campus_id=CMP-DGI-001")
    assert ev_list.status_code == 200
    assert len(ev_list.json()["scenario_comparisons"]) == 5

    # Verify trust entity
    trust = test_client.post(
        "/api/v1/trust/verify",
        json={
            "campus_id": "CMP-DGI-001",
            "entity_type": "restaurant",
            "entity_id": "RST-DGI-03",
            "verification_state": "verified",
            "verification_notes": "Verified post-capacity upgrade",
        },
        headers=_auth_header(campus_admin_tok),
    )
    assert trust.status_code == 200
    assert trust.json()["verification_state"] == "verified"

    # Platform admin onboards a new campus cleanly
    cmp_res = test_client.post(
        "/api/v1/campuses",
        json={
            "slug": "pilot-west-campus",
            "name": "Pilot West Campus (DEMO)",
            "short_name": "Pilot West",
            "city": "Noida",
            "state": "Uttar Pradesh",
            "center_lat": 28.5355,
            "center_lng": 77.3910,
            "student_population_estimate": 4200,
            "is_demo_data": True,
        },
        headers=_auth_header(platform_tok),
    )
    assert cmp_res.status_code == 201
    assert cmp_res.json()["slug"] == "pilot-west-campus"
