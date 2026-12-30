"""Idempotent database seeding for Swiggy CampusOS."""
from datetime import datetime, timedelta, timezone
import json
import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import ROLE_PERMISSIONS, hash_password
from app.models.campus import (
    Campus,
    CampusAccessRule,
    CampusBoundary,
    CampusBuilding,
    CampusGate,
    CampusZone,
)
from app.models.identity import Role, User
from app.models.intelligence import (
    AcademicCalendar,
    CampusEvent,
    CampusFoodReport,
    DemandObservation,
)
from app.models.operations import (
    AnalyticsSnapshot,
    DeliveryIssue,
    DeliveryZone,
    OperationalAlert,
    TrustVerification,
)
from app.models.restaurant import (
    FoodCategory,
    Restaurant,
    RestaurantAvailability,
    RestaurantCapacity,
    RestaurantOperatingHours,
    RestaurantUser,
)


ROLE_DESCRIPTIONS = {
    "student": "Campus student: view Campus Twin, forecasts, and submit availability/access reports",
    "restaurant_operator": "Restaurant partner: manage own outlet availability, prep capacity, and view demand signals",
    "campus_admin": "Campus administrator: map buildings/gates/rules, verify campus info, moderate reports, manage events",
    "delivery_ops_viewer": "Delivery operations viewer: inspect entry-point friction, handover zones, and log delivery issues",
    "business_analyst": "Swiggy business analyst: inspect aggregated multi-campus intelligence KPIs and exports",
    "platform_admin": "Platform administrator: full multi-campus governance, user role management, and system health",
}

CATEGORIES = [
    ("north-indian-meals", "North Indian Meals", "Parathas, curries, rajma-chawal, combos", "lunch", True),
    ("south-indian", "South Indian", "Dosa, idli, uttapam, filter coffee", "breakfast", True),
    ("quick-snacks-momos", "Quick Snacks & Momos", "Momos, rolls, sandwiches, chaat", "snacks", True),
    ("mess-thali", "Mess & Hostel Thali", "Scheduled campus mess and daily thali meals", "lunch", True),
    ("healthy-bowls", "Healthy Bowls & Salads", "High-protein bowls and lighter meal options", "dinner", True),
    ("late-night-comfort", "Late-Night Comfort", "Maggi, tea, coffee, midnight snack packs", "late_night", True),
]


def _circle_geojson(lat: float, lng: float, radius_m: float, points: int = 18) -> str:
    coords = []
    d_lat = radius_m / 111320.0
    d_lng = radius_m / (111320.0 * math.cos(math.radians(lat)))
    for i in range(points + 1):
        angle = 2 * math.pi * i / points
        coords.append([round(lng + d_lng * math.cos(angle), 6), round(lat + d_lat * math.sin(angle), 6)])
    return json.dumps({"type": "Polygon", "coordinates": [coords]})


def _box_geojson(lat: float, lng: float, half_lat: float, half_lng: float) -> str:
    ring = [
        [round(lng - half_lng, 6), round(lat - half_lat, 6)],
        [round(lng + half_lng, 6), round(lat - half_lat, 6)],
        [round(lng + half_lng, 6), round(lat + half_lat, 6)],
        [round(lng - half_lng, 6), round(lat + half_lat, 6)],
        [round(lng - half_lng, 6), round(lat - half_lat, 6)],
    ]
    return json.dumps({"type": "Polygon", "coordinates": [ring]})


def ensure_seed_data(db: Session) -> dict:
    """Seed roles, categories, and clearly labeled demo campus intelligence data if missing."""
    settings = get_settings()

    # 1. Roles (always required)
    role_map: dict[str, Role] = {}
    for role_name, desc in ROLE_DESCRIPTIONS.items():
        role = db.scalar(select(Role).where(Role.name == role_name))
        if not role:
            role = Role(
                name=role_name,
                description=desc,
                permissions_json=json.dumps(sorted(ROLE_PERMISSIONS[role_name])),
            )
            db.add(role)
            db.flush()
        role_map[role_name] = role

    # 2. Food categories
    cat_map: dict[str, FoodCategory] = {}
    for slug, name, desc, window, veg in CATEGORIES:
        cat = db.scalar(select(FoodCategory).where(FoodCategory.slug == slug))
        if not cat:
            cat = FoodCategory(
                slug=slug,
                name=name,
                description=desc,
                typical_meal_window=window,
                is_veg_friendly=veg,
            )
            db.add(cat)
            db.flush()
        cat_map[slug] = cat

    db.commit()

    if not settings.demo_seed:
        return {"seeded_demo": False}

    # Check if pilot campus already exists
    existing_campus = db.scalar(select(Campus).where(Campus.slug == "dgi-greater-noida"))
    if existing_campus:
        return {"seeded_demo": False, "campus_id": existing_campus.id}

    now = datetime.now(timezone.utc)

    # 3. Pilot Campus (DGI Greater Noida) + Second Comparison Campus (Sample Campus B)
    # Coordinates represent an approximate Knowledge Park III Greater Noida anchor;
    # all internal buildings/gates/zones are explicitly marked as sample_demo pending admin verification.
    dgi = Campus(
        id="CMP-DGI-001",
        slug="dgi-greater-noida",
        name="Dronacharya Group of Institutions (Sample Twin)",
        short_name="DGI Greater Noida",
        city="Greater Noida",
        state="Uttar Pradesh",
        country="India",
        center_lat=28.4744,
        center_lng=77.4840,
        zoom_level=16,
        timezone="Asia/Kolkata",
        verification_status="sample_demo",
        is_demo_data=True,
        student_population_estimate=2800,
        status="active",
    )
    campus_b = Campus(
        id="CMP-DEMO-002",
        slug="north-park-institute-demo",
        name="North Park Engineering Campus (DEMO COMPARISON)",
        short_name="North Park Demo",
        city="Greater Noida",
        state="Uttar Pradesh",
        country="India",
        center_lat=28.4635,
        center_lng=77.5015,
        zoom_level=16,
        timezone="Asia/Kolkata",
        verification_status="sample_demo",
        is_demo_data=True,
        student_population_estimate=3400,
        status="active",
    )
    db.add_all([dgi, campus_b])
    db.flush()

    # 4. Demo users across all 6 roles (for reproducible investor demo walkthrough)
    demo_accounts = [
        ("USR-DEMO-STUDENT", "student@dgi-demo.edu", "Aarav Sharma (Demo Student)", "student", dgi.id, True),
        ("USR-DEMO-OPERATOR", "operator@dgi-demo.edu", "Meera Verma (Demo Outlet Operator)", "restaurant_operator", dgi.id, True),
        ("USR-DEMO-CAMPUSADM", "campusadmin@dgi-demo.edu", "Dr. R. Kapoor (Demo Campus Admin)", "campus_admin", dgi.id, True),
        ("USR-DEMO-DELIVERY", "deliveryops@dgi-demo.edu", "Vikram Singh (Demo Delivery Ops)", "delivery_ops_viewer", dgi.id, True),
        ("USR-DEMO-ANALYST", "analyst@dgi-demo.edu", "Neha Kulkarni (Demo BI Analyst)", "business_analyst", None, True),
        ("USR-DEMO-PLATFORM", "platformadmin@dgi-demo.edu", "Platform Governance (Demo Admin)", "platform_admin", None, True),
    ]
    user_map: dict[str, User] = {}
    for uid, email, full_name, role_name, cid, verified in demo_accounts:
        p_hash, p_salt = hash_password("CampusOSDemo#2026")
        user = User(
            id=uid,
            email=email,
            full_name=full_name,
            password_hash=p_hash,
            password_salt=p_salt,
            role_id=role_map[role_name].id,
            campus_id=cid,
            is_active=True,
            is_verified=verified,
        )
        db.add(user)
        user_map[role_name] = user
    db.flush()

    # 5. Campus Boundary (Sample Demo)
    db.add(
        CampusBoundary(
            id="BND-DGI-001",
            campus_id=dgi.id,
            name="DGI Sample Pilot Perimeter (Unverified)",
            polygon_geojson=_box_geojson(28.4744, 77.4840, 0.0026, 0.0032),
            source_label="DEMO DATA · Awaiting Campus Admin Survey",
            verified=False,
            updated_by=user_map["campus_admin"].id,
        )
    )
    db.add(
        CampusBoundary(
            id="BND-DEMO-002",
            campus_id=campus_b.id,
            name="North Park Sample Perimeter",
            polygon_geojson=_box_geojson(28.4635, 77.5015, 0.0024, 0.0029),
            source_label="DEMO DATA",
            verified=False,
        )
    )

    # 6. Campus Zones for DGI + 2 zones for Campus B
    zones_dgi = [
        ("ZON-DGI-HOSTEL", "HOSTEL-NORTH", "North Hostel & Study Zone (Sample)", "hostel_cluster", 28.4760, 77.4822, 780),
        ("ZON-DGI-ACAD", "ACAD-CORE", "Academic Block & Labs Core (Sample)", "academic_core", 28.4744, 77.4840, 1250),
        ("ZON-DGI-MESS", "MESS-PLAZA", "Central Mess & Courtyard Hub (Sample)", "mess_hub", 28.4733, 77.4833, 450),
        ("ZON-DGI-GATE1", "GATE-1-CORR", "Main Entry Gate Corridor (Sample)", "gate_corridor", 28.4722, 77.4852, 320),
        ("ZON-DGI-STRIP", "KP-FOOD-STRIP", "Adjacent Food Kiosk Strip (Sample)", "commercial_fringe", 28.4754, 77.4864, 410),
    ]
    zone_objs: dict[str, CampusZone] = {}
    for zid, code, name, ztype, lat, lng, pop in zones_dgi:
        z = CampusZone(
            id=zid,
            campus_id=dgi.id,
            code=code,
            name=name,
            zone_type=ztype,
            center_lat=lat,
            center_lng=lng,
            polygon_geojson=_box_geojson(lat, lng, 0.00075, 0.00095),
            active_population_estimate=pop,
            is_demo_data=True,
        )
        db.add(z)
        zone_objs[zid] = z

    z_b1 = CampusZone(
        id="ZON-CMPB-01",
        campus_id=campus_b.id,
        code="NP-HOSTEL",
        name="North Park Hostel Zone (Sample)",
        zone_type="hostel_cluster",
        center_lat=28.4642,
        center_lng=77.5010,
        polygon_geojson=_box_geojson(28.4642, 77.5010, 0.0008, 0.0009),
        active_population_estimate=1100,
        is_demo_data=True,
    )
    z_b2 = CampusZone(
        id="ZON-CMPB-02",
        campus_id=campus_b.id,
        code="NP-ACAD",
        name="North Park Academic Quad (Sample)",
        zone_type="academic_core",
        center_lat=28.4628,
        center_lng=77.5022,
        polygon_geojson=_box_geojson(28.4628, 77.5022, 0.0008, 0.0009),
        active_population_estimate=1650,
        is_demo_data=True,
    )
    db.add_all([z_b1, z_b2])
    db.flush()

    # 7. Buildings (Sample Demo)
    buildings = [
        ("BLD-DGI-01", "ZON-DGI-ACAD", "Academic Block A (Sample)", "academic", 4, 700, 28.4746, 77.4838, "Main classrooms & exam halls"),
        ("BLD-DGI-02", "ZON-DGI-ACAD", "Innovation & Computer Labs (Sample)", "academic", 3, 450, 28.4740, 77.4847, "Late afternoon lab rush 15:00–17:30"),
        ("BLD-DGI-03", "ZON-DGI-HOSTEL", "Boys Hostel Block H1 (Sample)", "hostel", 5, 420, 28.4762, 77.4820, "High late-night snack demand after 21:30"),
        ("BLD-DGI-04", "ZON-DGI-HOSTEL", "Girls Hostel Block H2 (Sample)", "hostel", 4, 360, 28.4757, 77.4828, "Gate handover point mandatory after 20:30"),
        ("BLD-DGI-05", "ZON-DGI-MESS", "Central Campus Mess Hall (Sample)", "mess", 2, 480, 28.4733, 77.4833, "Scheduled meal windows; peak at 13:00"),
        ("BLD-DGI-06", "ZON-DGI-ACAD", "Central Library & Reading Hall (Sample)", "library", 2, 260, 28.4749, 77.4831, "Extended hours during exam weeks"),
    ]
    for bid, zid, name, btype, floors, cap, lat, lng, note in buildings:
        db.add(
            CampusBuilding(
                id=bid,
                campus_id=dgi.id,
                zone_id=zid,
                name=name,
                building_type=btype,
                floors=floors,
                capacity_estimate=cap,
                lat=lat,
                lng=lng,
                access_notes=note,
                verification_status="sample_demo",
                is_demo_data=True,
            )
        )

    # 8. Gates & Access Rules (Sample Demo)
    gates = [
        ("GAT-DGI-01", "ZON-DGI-GATE1", "Main Academic Gate 1 (Sample)", "G1", 28.4721, 77.4852, "open", True, True, "06:00–22:00 · Primary delivery handover bay"),
        ("GAT-DGI-02", "ZON-DGI-HOSTEL", "Hostel Perimeter Gate 2 (Sample)", "G2", 28.4765, 77.4816, "restricted", False, True, "Handover at security kiosk only; no 2-wheelers inside"),
        ("GAT-DGI-03", "ZON-DGI-STRIP", "East Kiosk Pedestrian Gate 3 (Sample)", "G3", 28.4751, 77.4861, "peak_congestion", False, True, "Congested 12:45–14:00 lunch break"),
    ]
    for gid, zid, name, code, lat, lng, astat, veh, hand, hrs in gates:
        db.add(
            CampusGate(
                id=gid,
                campus_id=dgi.id,
                zone_id=zid,
                name=name,
                gate_code=code,
                lat=lat,
                lng=lng,
                accessibility_status=astat,
                vehicle_allowed=veh,
                delivery_handover_allowed=hand,
                operating_hours_note=hrs,
                verification_status="sample_demo",
                is_demo_data=True,
            )
        )
    db.flush()

    db.add_all([
        CampusAccessRule(
            id="ACR-DGI-01",
            campus_id=dgi.id,
            gate_id="GAT-DGI-02",
            zone_id="ZON-DGI-HOSTEL",
            title="Hostel Evening Handover Restriction (Simulated)",
            rule_type="handover_only",
            description="Delivery riders wait at Gate 2 security bay after 20:30; 6-minute avg walk from Hostel H1/H2.",
            start_time="20:30",
            end_time="23:59",
            active_days="Mon-Sun",
            is_active=True,
            severity="high",
            source_type="simulated",
            created_by=user_map["campus_admin"].id,
        ),
        CampusAccessRule(
            id="ACR-DGI-02",
            campus_id=dgi.id,
            gate_id="GAT-DGI-01",
            zone_id="ZON-DGI-GATE1",
            title="Exam Week Midday Vehicle Screening (Simulated)",
            rule_type="security_check",
            description="Additional ID verification at Gate 1 between 12:00 and 14:00 adds ~4 minutes delivery friction.",
            start_time="12:00",
            end_time="14:00",
            active_days="Mon-Sat",
            is_active=True,
            severity="medium",
            source_type="simulated",
            created_by=user_map["campus_admin"].id,
        ),
    ])

    # 9. Restaurants, Operator Assignment, Operating Hours, Capacity & Availability
    restaurants_seed = [
        ("RST-DGI-01", dgi.id, "ZON-DGI-STRIP", "Roll & Bowl Kitchen (Demo)", "external_partner", "Rolls, Bowls, North Indian", "KP Food Strip Bay 4 (Sample)", 28.4756, 77.4865, 1600, "open", 16, "verified", 48, 36, 17, 75.0, 5, "normal"),
        ("RST-DGI-02", dgi.id, "ZON-DGI-MESS", "Campus Central Mess (Demo)", "hostel_mess", "Daily Thali, Dal-Roti, Breakfast", "Central Mess Hall (Sample)", 28.4733, 77.4834, 600, "open", 8, "verified", 120, 92, 9, 76.7, 8, "normal"),
        ("RST-DGI-03", dgi.id, "ZON-DGI-HOSTEL", "Midnight Chai & Maggi Hub (Demo)", "campus_canteen", "Tea, Coffee, Maggi, Sandwiches", "Near Hostel Gate 2 (Sample)", 28.4761, 77.4829, 900, "busy", 22, "sample_demo", 32, 30, 24, 93.8, 3, "strained"),
        ("RST-DGI-04", dgi.id, "ZON-DGI-GATE1", "South Spice Express (Demo)", "cloud_kitchen", "Dosa, Idli, Meals", "Gate 1 Commercial Block (Sample)", 28.4720, 77.4858, 1800, "open", 15, "sample_demo", 42, 24, 15, 57.1, 4, "normal"),
        ("RST-DGI-05", dgi.id, "ZON-DGI-ACAD", "Academic Courtyard Kiosk (Demo)", "kiosk", "Beverages, Patties, Quick Combos", "Academic Quad East (Sample)", 28.4743, 77.4844, 500, "paused", 14, "pending", 28, 0, 14, 0.0, 2, "offline"),
        ("RST-CMPB-01", campus_b.id, "ZON-CMPB-01", "North Park Bistro (Demo)", "external_partner", "Combos, Wraps, Meals", "North Park Gate (Sample)", 28.4638, 77.5018, 1500, "open", 18, "sample_demo", 50, 31, 18, 62.0, 5, "normal"),
    ]
    for (rid, cid, zid, name, otype, cuisine, addr, lat, lng, rad, ostatus, prep, vstat,
         max_ord, act_ord, cprep, load_pct, staff, cstat) in restaurants_seed:
        db.add(
            Restaurant(
                id=rid,
                campus_id=cid,
                zone_id=zid,
                name=name,
                outlet_type=otype,
                cuisine_summary=cuisine,
                address_note=addr,
                lat=lat,
                lng=lng,
                delivery_radius_m=rad,
                coverage_geojson=_circle_geojson(lat, lng, rad),
                operating_status=ostatus,
                avg_prep_minutes=prep,
                verification_status=vstat,
                is_demo_data=True,
            )
        )
        db.flush()
        db.add(
            RestaurantCapacity(
                restaurant_id=rid,
                max_orders_per_hour=max_ord,
                active_orders_per_hour=act_ord,
                current_prep_minutes=cprep,
                kitchen_load_pct=load_pct,
                staff_available=staff,
                capacity_status=cstat,
                notes="Initial sample capacity profile",
                updated_by=user_map["restaurant_operator"].id,
            )
        )
        for day in range(7):
            db.add(
                RestaurantOperatingHours(
                    restaurant_id=rid,
                    day_of_week=day,
                    open_time="08:00" if otype != "campus_canteen" else "11:00",
                    close_time="23:30" if otype != "kiosk" else "19:00",
                    is_closed=False,
                )
            )

    # Link demo operator to RST-DGI-01 & RST-DGI-03 (shows multi-outlet or primary outlet ownership)
    db.add(RestaurantUser(restaurant_id="RST-DGI-01", user_id=user_map["restaurant_operator"].id, operator_role="owner"))
    db.add(RestaurantUser(restaurant_id="RST-DGI-03", user_id=user_map["restaurant_operator"].id, operator_role="manager"))

    # Restaurant availability entries
    db.add_all([
        RestaurantAvailability(
            restaurant_id="RST-DGI-01",
            category_id=cat_map["north-indian-meals"].id,
            item_or_category_name="Paneer & Dal Meal Bowls",
            availability_status="available",
            source_type="restaurant_confirmed",
            note="Fresh batch active until 22:30",
            updated_by=user_map["restaurant_operator"].id,
        ),
        RestaurantAvailability(
            restaurant_id="RST-DGI-03",
            category_id=cat_map["late-night-comfort"].id,
            item_or_category_name="Late-Night Maggi & Chai Counter",
            availability_status="limited",
            source_type="restaurant_confirmed",
            note="High hostel queue; 24m prep estimate",
            updated_by=user_map["restaurant_operator"].id,
        ),
        RestaurantAvailability(
            restaurant_id="RST-DGI-02",
            category_id=cat_map["mess-thali"].id,
            item_or_category_name="Evening Hostel Mess Dinner Thali",
            availability_status="available",
            source_type="simulated",
            note="19:30–21:30 mess service window",
        ),
    ])

    # 10. Events & Academic Calendar (Sample Demo)
    db.add_all([
        AcademicCalendar(
            id="CAL-DGI-01",
            campus_id=dgi.id,
            term_name="Odd Semester 2026 (Sample)",
            phase_type="end_sem_exam",
            start_date=(now + timedelta(days=1)).strftime("%Y-%m-%d"),
            end_date=(now + timedelta(days=10)).strftime("%Y-%m-%d"),
            late_night_demand_factor=1.42,
            notes="Sample academic phase driving late-night hostel study demand",
            created_by=user_map["campus_admin"].id,
        ),
        CampusEvent(
            id="EVT-DGI-01",
            campus_id=dgi.id,
            zone_id="ZON-DGI-HOSTEL",
            title="End-Semester Study Sprint Week (Simulated)",
            event_type="examination",
            description="Simulated evening & late-night demand surge across Hostel Cluster and Library.",
            starts_at=now + timedelta(hours=2),
            ends_at=now + timedelta(days=5),
            expected_attendance=1400,
            demand_multiplier=1.38,
            status="active",
            source_type="simulated",
            created_by=user_map["campus_admin"].id,
        ),
        CampusEvent(
            id="EVT-DGI-02",
            campus_id=dgi.id,
            zone_id="ZON-DGI-ACAD",
            title="Annual Tech & Robotics Expo (Simulated)",
            event_type="cultural",
            description="Simulated high-attendance daytime event near Academic Core.",
            starts_at=now + timedelta(days=3),
            ends_at=now + timedelta(days=4),
            expected_attendance=2200,
            demand_multiplier=1.55,
            status="scheduled",
            source_type="simulated",
            created_by=user_map["campus_admin"].id,
        ),
    ])

    # 11. Historical Demand Observations (48 hours across DGI zones so baseline & ML models have real data)
    zone_base_profiles = {
        "ZON-DGI-HOSTEL": (34.0, 28.0),
        "ZON-DGI-ACAD": (46.0, 42.0),
        "ZON-DGI-MESS": (58.0, 62.0),
        "ZON-DGI-GATE1": (26.0, 30.0),
        "ZON-DGI-STRIP": (38.0, 44.0),
    }
    cat_list = list(cat_map.values())
    for hours_ago in range(48, 0, -1):
        ts = now - timedelta(hours=hours_ago)
        hr = ts.hour
        # Realistic Indian campus meal curve: breakfast 8-10, lunch 12-14, snacks 17-19, dinner 20-22, late-night hostel 23-1
        meal_factor = 0.35
        if 8 <= hr <= 10:
            meal_factor = 0.95
        elif 12 <= hr <= 14:
            meal_factor = 1.45
        elif 17 <= hr <= 19:
            meal_factor = 1.15
        elif 20 <= hr <= 22:
            meal_factor = 1.35
        elif hr >= 23 or hr <= 1:
            meal_factor = 0.85

        for idx, (zid, (base_d, base_s)) in enumerate(zone_base_profiles.items()):
            # Hostel peaks higher at night; academic peaks higher at lunch
            zone_hour_adj = 1.0
            if zid == "ZON-DGI-HOSTEL" and (hr >= 20 or hr <= 1):
                zone_hour_adj = 1.35
            elif zid == "ZON-DGI-ACAD" and (9 <= hr <= 17):
                zone_hour_adj = 1.25
            elif zid == "ZON-DGI-ACAD" and (hr >= 20 or hr <= 6):
                zone_hour_adj = 0.25

            wave = 1.0 + 0.08 * math.sin((hours_ago + idx) * 0.7)
            demand = round(base_d * meal_factor * zone_hour_adj * wave, 1)
            supply = round(base_s * (0.95 if hr >= 22 else 1.05), 1)
            db.add(
                DemandObservation(
                    campus_id=dgi.id,
                    zone_id=zid,
                    category_id=cat_list[(hours_ago + idx) % len(cat_list)].id,
                    observed_at=ts,
                    hour_bucket=hr,
                    observed_demand_units=demand,
                    active_supply_units=supply,
                    source_type="simulated",
                    weather_condition="clear" if hours_ago % 7 != 0 else "light_rain",
                    temperature_c=24.0 + (hr % 8) * 0.9,
                    is_exam_period=zid == "ZON-DGI-HOSTEL" and hours_ago < 12,
                    is_event_active=False,
                    notes="Synthetic baseline observation for demo evaluation",
                )
            )

    # Campus B sample observations
    for hours_ago in range(24, 0, -2):
        ts = now - timedelta(hours=hours_ago)
        db.add(
            DemandObservation(
                campus_id=campus_b.id,
                zone_id=z_b1.id,
                category_id=cat_map["quick-snacks-momos"].id,
                observed_at=ts,
                hour_bucket=ts.hour,
                observed_demand_units=42.0,
                active_supply_units=38.0,
                source_type="simulated",
                weather_condition="clear",
                temperature_c=26.5,
            )
        )

    # 12. Initial Student Reports (Sample Demo)
    db.add_all([
        CampusFoodReport(
            id="RPT-DGI-001",
            campus_id=dgi.id,
            zone_id="ZON-DGI-ACAD",
            restaurant_id="RST-DGI-05",
            category_id=cat_map["quick-snacks-momos"].id,
            reporter_id=user_map["student"].id,
            report_type="outlet_closed",
            title="Academic Courtyard Kiosk shutter down during afternoon break",
            description="Sample report: Kiosk closed at 15:10 without updated hours on listing.",
            reported_status="closed",
            duplicate_group_key=f"{dgi.id}:RST-DGI-05:outlet_closed",
            abuse_score=0.05,
            moderation_status="verified",
            expires_at=now + timedelta(hours=6),
            is_demo_data=True,
        ),
        CampusFoodReport(
            id="RPT-DGI-002",
            campus_id=dgi.id,
            zone_id="ZON-DGI-HOSTEL",
            restaurant_id="RST-DGI-03",
            category_id=cat_map["late-night-comfort"].id,
            reporter_id=user_map["student"].id,
            report_type="category_unavailable",
            title="Late-night snack queue backed up at Hostel Gate 2",
            description="Sample report: 25+ min wait reported for Maggi & beverages.",
            reported_status="limited",
            duplicate_group_key=f"{dgi.id}:RST-DGI-03:category_unavailable",
            abuse_score=0.1,
            moderation_status="pending",
            expires_at=now + timedelta(hours=4),
            is_demo_data=True,
        ),
    ])

    # 13. Delivery Zones & Simulated Issues
    db.add_all([
        DeliveryZone(
            id="DLZ-DGI-01",
            campus_id=dgi.id,
            zone_id="ZON-DGI-GATE1",
            primary_gate_id="GAT-DGI-01",
            handover_point_name="Gate 1 Main Security Handover Bay (Sample)",
            handover_lat=28.4721,
            handover_lng=77.4852,
            navigation_friction_score=0.34,
            avg_handover_minutes=4.8,
            failed_handover_rate_pct=2.9,
            completed_deliveries_sample=310,
            active_restrictions_count=1,
            status="moderate_friction",
            is_simulated=True,
        ),
        DeliveryZone(
            id="DLZ-DGI-02",
            campus_id=dgi.id,
            zone_id="ZON-DGI-HOSTEL",
            primary_gate_id="GAT-DGI-02",
            handover_point_name="Gate 2 Hostel Security Kiosk (Sample)",
            handover_lat=28.4765,
            handover_lng=77.4816,
            navigation_friction_score=0.68,
            avg_handover_minutes=8.2,
            failed_handover_rate_pct=7.4,
            completed_deliveries_sample=245,
            active_restrictions_count=1,
            status="high_friction",
            is_simulated=True,
        ),
        DeliveryZone(
            id="DLZ-DGI-03",
            campus_id=dgi.id,
            zone_id="ZON-DGI-STRIP",
            primary_gate_id="GAT-DGI-03",
            handover_point_name="East Kiosk Pedestrian Gate 3 (Sample)",
            handover_lat=28.4751,
            handover_lng=77.4861,
            navigation_friction_score=0.41,
            avg_handover_minutes=5.4,
            failed_handover_rate_pct=3.8,
            completed_deliveries_sample=190,
            active_restrictions_count=0,
            status="moderate_friction",
            is_simulated=True,
        ),
    ])
    db.add_all([
        DeliveryIssue(
            id="DLI-DGI-01",
            campus_id=dgi.id,
            zone_id="ZON-DGI-HOSTEL",
            gate_id="GAT-DGI-02",
            reporter_id=user_map["delivery_ops_viewer"].id,
            issue_type="gate_blocked",
            severity="high",
            description="Simulated issue: 2-wheelers restricted past Gate 2 after 20:30; causes handover queue congestion.",
            failed_handover=True,
            status="open",
            is_simulated=True,
        ),
        DeliveryIssue(
            id="DLI-DGI-02",
            campus_id=dgi.id,
            zone_id="ZON-DGI-GATE1",
            gate_id="GAT-DGI-01",
            reporter_id=user_map["delivery_ops_viewer"].id,
            issue_type="security_hold",
            severity="medium",
            description="Simulated issue: Midday badge check adds 4 min wait at Gate 1.",
            failed_handover=False,
            status="acknowledged",
            is_simulated=True,
        ),
    ])

    # 14. Trust Verifications
    db.add_all([
        TrustVerification(
            campus_id=dgi.id,
            entity_type="restaurant",
            entity_id="RST-DGI-01",
            verification_state="verified",
            freshness_hours=1.5,
            reliability_score=0.92,
            confirmed_by_operator=True,
            verified_by=user_map["campus_admin"].id,
            verification_notes="Operator confirmed kitchen capacity & hours (demo)",
            expires_at=now + timedelta(days=7),
        ),
        TrustVerification(
            campus_id=dgi.id,
            entity_type="restaurant",
            entity_id="RST-DGI-03",
            verification_state="needs_review",
            freshness_hours=9.0,
            reliability_score=0.68,
            confirmed_by_operator=False,
            verification_notes="Pending review following high load student report",
            expires_at=now + timedelta(days=2),
        ),
        TrustVerification(
            campus_id=dgi.id,
            entity_type="campus",
            entity_id=dgi.id,
            verification_state="unverified_sample",
            freshness_hours=24.0,
            reliability_score=0.55,
            confirmed_by_operator=False,
            verification_notes="Initial DGI layout uses sample coordinates until campus admin verifies physical survey",
        ),
    ])

    # 15. Operational Alerts & BI Analytics Snapshots
    db.add_all([
        OperationalAlert(
            id="ALT-DGI-01",
            campus_id=dgi.id,
            zone_id="ZON-DGI-HOSTEL",
            restaurant_id="RST-DGI-03",
            alert_type="supply_gap",
            severity="critical",
            title="Predicted Hostel Cluster Late-Night Supply Deficit (Simulated)",
            description="North Hostel zone projected demand (52 orders/hr) exceeds local late-night outlet capacity (30/hr).",
            data_source="Campus Intelligence Engine · Baseline Demand Model (DEMO DATA)",
            confidence_score=0.79,
            truth_label="forecast",
            recommended_action="Prompt Midnight Chai & Maggi Hub or Roll & Bowl Kitchen to increase prep capacity and pre-stage Gate 2 handover.",
            status="active",
        ),
        OperationalAlert(
            id="ALT-DGI-02",
            campus_id=dgi.id,
            zone_id="ZON-DGI-HOSTEL",
            alert_type="delivery_friction",
            severity="warning",
            title="Elevated Handover Friction at Hostel Gate 2 (Simulated)",
            description="Simulated 7.4% failed handover rate at Gate 2 after 20:30 due to perimeter restriction.",
            data_source="Delivery Intelligence Module (DEMO DATA)",
            confidence_score=0.84,
            truth_label="simulated",
            recommended_action="Pin Gate 2 security kiosk as mandatory handover waypoint and notify students 3 minutes prior to arrival.",
            status="active",
        ),
    ])

    for days_back in range(6, -1, -1):
        d_str = (now - timedelta(days=days_back)).strftime("%Y-%m-%d")
        db.add(
            AnalyticsSnapshot(
                campus_id=dgi.id,
                snapshot_date=d_str,
                period_type="daily",
                active_students_count=420 + (6 - days_back) * 18,
                participating_restaurants_count=5,
                forecast_coverage_pct=86.5 + (6 - days_back) * 1.1,
                forecast_accuracy_pct=81.2 + (6 - days_back) * 0.8,
                availability_mismatch_pct=round(14.5 - (6 - days_back) * 0.7, 1),
                capacity_utilization_pct=71.0 + (6 - days_back) * 1.6,
                delivery_issue_rate_pct=round(6.8 - (6 - days_back) * 0.3, 1),
                failed_handovers_pct=round(4.9 - (6 - days_back) * 0.2, 1),
                completed_orders_sample=295 + (6 - days_back) * 22,
                repeat_usage_pct=61.5 + (6 - days_back) * 1.2,
                is_demo_data=True,
            )
        )
        db.add(
            AnalyticsSnapshot(
                campus_id=campus_b.id,
                snapshot_date=d_str,
                period_type="daily",
                active_students_count=510 + (6 - days_back) * 12,
                participating_restaurants_count=1,
                forecast_coverage_pct=78.0 + (6 - days_back) * 0.9,
                forecast_accuracy_pct=77.5 + (6 - days_back) * 0.6,
                availability_mismatch_pct=16.2,
                capacity_utilization_pct=64.0,
                delivery_issue_rate_pct=5.2,
                failed_handovers_pct=3.6,
                completed_orders_sample=210 + (6 - days_back) * 14,
                repeat_usage_pct=54.0,
                is_demo_data=True,
            )
        )

    db.commit()
    return {"seeded_demo": True, "campus_id": dgi.id}
