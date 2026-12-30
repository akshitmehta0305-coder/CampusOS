"""Campus registration, Campus Twin map, zones, buildings, gates, and access rules (/api/v1/campuses)."""
import json

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    CurrentUserContext,
    assert_campus_tenant_access,
    get_current_user,
    require_permission,
    write_audit_log,
)
from app.db.session import get_db
from app.models.campus import (
    Campus,
    CampusAccessRule,
    CampusBoundary,
    CampusBuilding,
    CampusGate,
    CampusZone,
)
from app.models.intelligence import CampusFoodReport
from app.models.restaurant import Restaurant, RestaurantAvailability, RestaurantCapacity
from app.schemas.common import (
    BuildingCreateRequest,
    CampusCreateRequest,
    GateCreateRequest,
    GateUpdateRequest,
    ZoneCreateRequest,
)
from app.services.intelligence_engine import FeatureEngineeringService


router = APIRouter(prefix="/api/v1/campuses", tags=["Campus Twin"])


def _serialize_campus(c: Campus) -> dict:
    return {
        "id": c.id,
        "slug": c.slug,
        "name": c.name,
        "short_name": c.short_name,
        "city": c.city,
        "state": c.state,
        "country": c.country,
        "center_lat": c.center_lat,
        "center_lng": c.center_lng,
        "zoom_level": c.zoom_level,
        "timezone": c.timezone,
        "verification_status": c.verification_status,
        "is_demo_data": c.is_demo_data,
        "student_population_estimate": c.student_population_estimate,
        "status": c.status,
    }


@router.get("")
def list_campuses(db: Session = Depends(get_db)):
    campuses = db.scalars(select(Campus).order_by(Campus.created_at.asc())).all()
    return {
        "campuses": [_serialize_campus(c) for c in campuses],
        "notice": "Campuses marked sample_demo use illustrative boundaries/coordinates until verified by an authorized campus administrator.",
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_campus(
    payload: CampusCreateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permission("campus:write")),
    db: Session = Depends(get_db),
):
    if ctx.role not in {"platform_admin", "campus_admin"}:
        raise HTTPException(status_code=403, detail="Only administrators can register campuses")
    if db.scalar(select(Campus).where(Campus.slug == payload.slug)):
        raise HTTPException(status_code=409, detail="Campus slug already exists")

    campus = Campus(
        slug=payload.slug,
        name=payload.name,
        short_name=payload.short_name,
        city=payload.city,
        state=payload.state,
        center_lat=payload.center_lat,
        center_lng=payload.center_lng,
        zoom_level=payload.zoom_level,
        student_population_estimate=payload.student_population_estimate,
        verification_status="sample_demo" if payload.is_demo_data else "pending_verification",
        is_demo_data=payload.is_demo_data,
        created_by=ctx.id,
    )
    db.add(campus)
    db.flush()

    # Default boundary box around campus center
    d_lat, d_lng = 0.0024, 0.0030
    poly = {
        "type": "Polygon",
        "coordinates": [[
            [round(payload.center_lng - d_lng, 6), round(payload.center_lat - d_lat, 6)],
            [round(payload.center_lng + d_lng, 6), round(payload.center_lat - d_lat, 6)],
            [round(payload.center_lng + d_lng, 6), round(payload.center_lat + d_lat, 6)],
            [round(payload.center_lng - d_lng, 6), round(payload.center_lat + d_lat, 6)],
            [round(payload.center_lng - d_lng, 6), round(payload.center_lat - d_lat, 6)],
        ]],
    }
    db.add(
        CampusBoundary(
            campus_id=campus.id,
            name=f"{campus.short_name} Initial Perimeter",
            polygon_geojson=json.dumps(poly),
            source_label="DEMO DATA" if payload.is_demo_data else "Admin Registered",
            verified=not payload.is_demo_data,
            updated_by=ctx.id,
        )
    )
    write_audit_log(
        db,
        actor=ctx,
        action="campus.create",
        resource_type="campus",
        resource_id=campus.id,
        campus_id=campus.id,
        request=request,
    )
    db.commit()
    return _serialize_campus(campus)


@router.get("/{campus_id}")
def get_campus(campus_id: str, db: Session = Depends(get_db)):
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")
    return _serialize_campus(campus)


@router.get("/{campus_id}/zones")
def get_campus_zones(campus_id: str, db: Session = Depends(get_db)):
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")
    zones = db.scalars(select(CampusZone).where(CampusZone.campus_id == campus_id)).all()
    supply_map = FeatureEngineeringService.zone_supply_capacity(db, campus_id)
    return {
        "campus_id": campus_id,
        "zones": [
            {
                "id": z.id,
                "code": z.code,
                "name": z.name,
                "zone_type": z.zone_type,
                "center_lat": z.center_lat,
                "center_lng": z.center_lng,
                "polygon_geojson": json.loads(z.polygon_geojson or "{}"),
                "active_population_estimate": z.active_population_estimate,
                "supply_summary": supply_map.get(z.id, {"max_capacity": 0, "active_load": 0, "open_outlets": 0}),
                "is_demo_data": z.is_demo_data,
            }
            for z in zones
        ],
    }


@router.post("/{campus_id}/zones", status_code=status.HTTP_201_CREATED)
def create_campus_zone(
    campus_id: str,
    payload: ZoneCreateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permission("map:write")),
    db: Session = Depends(get_db),
):
    assert_campus_tenant_access(ctx, campus_id, write=True)
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")
    if db.scalar(select(CampusZone).where(CampusZone.campus_id == campus_id, CampusZone.code == payload.code)):
        raise HTTPException(status_code=409, detail="Zone code already exists for this campus")

    d_lat, d_lng = 0.00075, 0.00095
    poly = {
        "type": "Polygon",
        "coordinates": [[
            [round(payload.center_lng - d_lng, 6), round(payload.center_lat - d_lat, 6)],
            [round(payload.center_lng + d_lng, 6), round(payload.center_lat - d_lat, 6)],
            [round(payload.center_lng + d_lng, 6), round(payload.center_lat + d_lat, 6)],
            [round(payload.center_lng - d_lng, 6), round(payload.center_lat + d_lat, 6)],
            [round(payload.center_lng - d_lng, 6), round(payload.center_lat - d_lat, 6)],
        ]],
    }
    zone = CampusZone(
        campus_id=campus_id,
        code=payload.code.upper(),
        name=payload.name,
        zone_type=payload.zone_type,
        center_lat=payload.center_lat,
        center_lng=payload.center_lng,
        polygon_geojson=json.dumps(poly),
        active_population_estimate=payload.active_population_estimate,
        is_demo_data=campus.is_demo_data,
    )
    db.add(zone)
    write_audit_log(
        db,
        actor=ctx,
        action="campus.zone.create",
        resource_type="campus_zone",
        resource_id=payload.code,
        campus_id=campus_id,
        request=request,
    )
    db.commit()
    db.refresh(zone)
    return {
        "id": zone.id,
        "code": zone.code,
        "name": zone.name,
        "zone_type": zone.zone_type,
        "center_lat": zone.center_lat,
        "center_lng": zone.center_lng,
        "active_population_estimate": zone.active_population_estimate,
    }


@router.post("/{campus_id}/buildings", status_code=status.HTTP_201_CREATED)
def create_building(
    campus_id: str,
    payload: BuildingCreateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permission("map:write")),
    db: Session = Depends(get_db),
):
    assert_campus_tenant_access(ctx, campus_id, write=True)
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")
    building = CampusBuilding(
        campus_id=campus_id,
        zone_id=payload.zone_id,
        name=payload.name,
        building_type=payload.building_type,
        floors=payload.floors,
        capacity_estimate=payload.capacity_estimate,
        lat=payload.lat,
        lng=payload.lng,
        access_notes=payload.access_notes,
        verification_status="verified" if ctx.role in {"campus_admin", "platform_admin"} else "pending",
        is_demo_data=campus.is_demo_data,
    )
    db.add(building)
    write_audit_log(
        db,
        actor=ctx,
        action="campus.building.create",
        resource_type="campus_building",
        resource_id=payload.name,
        campus_id=campus_id,
        request=request,
    )
    db.commit()
    db.refresh(building)
    return {"id": building.id, "name": building.name, "building_type": building.building_type, "lat": building.lat, "lng": building.lng}


@router.post("/{campus_id}/gates", status_code=status.HTTP_201_CREATED)
def create_gate(
    campus_id: str,
    payload: GateCreateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permission("map:write")),
    db: Session = Depends(get_db),
):
    assert_campus_tenant_access(ctx, campus_id, write=True)
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")
    gate = CampusGate(
        campus_id=campus_id,
        zone_id=payload.zone_id,
        name=payload.name,
        gate_code=payload.gate_code.upper(),
        lat=payload.lat,
        lng=payload.lng,
        accessibility_status=payload.accessibility_status,
        vehicle_allowed=payload.vehicle_allowed,
        delivery_handover_allowed=payload.delivery_handover_allowed,
        operating_hours_note=payload.operating_hours_note,
        verification_status="verified",
        is_demo_data=campus.is_demo_data,
    )
    db.add(gate)
    write_audit_log(
        db,
        actor=ctx,
        action="campus.gate.create",
        resource_type="campus_gate",
        resource_id=gate.gate_code,
        campus_id=campus_id,
        request=request,
    )
    db.commit()
    db.refresh(gate)
    return {"id": gate.id, "name": gate.name, "gate_code": gate.gate_code, "accessibility_status": gate.accessibility_status}


@router.patch("/{campus_id}/gates/{gate_id}")
def update_gate(
    campus_id: str,
    gate_id: str,
    payload: GateUpdateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permission("map:write")),
    db: Session = Depends(get_db),
):
    assert_campus_tenant_access(ctx, campus_id, write=True)
    gate = db.get(CampusGate, gate_id)
    if not gate or gate.campus_id != campus_id:
        raise HTTPException(status_code=404, detail="Gate not found for campus")
    if payload.accessibility_status is not None:
        gate.accessibility_status = payload.accessibility_status
    if payload.vehicle_allowed is not None:
        gate.vehicle_allowed = payload.vehicle_allowed
    if payload.delivery_handover_allowed is not None:
        gate.delivery_handover_allowed = payload.delivery_handover_allowed
    if payload.operating_hours_note is not None:
        gate.operating_hours_note = payload.operating_hours_note
    if payload.verification_status is not None:
        gate.verification_status = payload.verification_status
    write_audit_log(
        db,
        actor=ctx,
        action="campus.gate.update",
        resource_type="campus_gate",
        resource_id=gate.id,
        campus_id=campus_id,
        request=request,
    )
    db.commit()
    return {"id": gate.id, "accessibility_status": gate.accessibility_status, "verification_status": gate.verification_status}


@router.get("/{campus_id}/map")
def get_campus_twin_map(campus_id: str, db: Session = Depends(get_db)):
    """Complete Campus Twin geospatial payload for Leaflet rendering and layer toggles."""
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")

    boundaries = db.scalars(select(CampusBoundary).where(CampusBoundary.campus_id == campus_id)).all()
    zones = db.scalars(select(CampusZone).where(CampusZone.campus_id == campus_id)).all()
    buildings = db.scalars(select(CampusBuilding).where(CampusBuilding.campus_id == campus_id)).all()
    gates = db.scalars(select(CampusGate).where(CampusGate.campus_id == campus_id)).all()
    rules = db.scalars(select(CampusAccessRule).where(CampusAccessRule.campus_id == campus_id, CampusAccessRule.is_active.is_(True))).all()
    restaurants = db.scalars(select(Restaurant).where(Restaurant.campus_id == campus_id)).all()
    capacities = {
        c.restaurant_id: c
        for c in db.scalars(select(RestaurantCapacity).join(Restaurant).where(Restaurant.campus_id == campus_id)).all()
    }
    availabilities = db.scalars(
        select(RestaurantAvailability).join(Restaurant).where(Restaurant.campus_id == campus_id)
    ).all()
    avail_by_rst: dict[str, list[dict]] = {}
    for av in availabilities:
        avail_by_rst.setdefault(av.restaurant_id, []).append(
            {
                "item_or_category_name": av.item_or_category_name,
                "availability_status": av.availability_status,
                "source_type": av.source_type,
                "note": av.note,
            }
        )

    supply_by_zone = FeatureEngineeringService.zone_supply_capacity(db, campus_id)
    recent_reports = db.scalars(
        select(CampusFoodReport)
        .where(CampusFoodReport.campus_id == campus_id)
        .order_by(CampusFoodReport.created_at.desc())
        .limit(12)
    ).all()

    zone_features = []
    for z in zones:
        sup = supply_by_zone.get(z.id, {"available_headroom": 0.0, "active_load": 0.0, "open_outlets": 0})
        est_demand = round(z.active_population_estimate * 0.048, 1)
        hotspot_score = round(min(1.0, est_demand / max(sup["available_headroom"], 18.0) / 1.4), 2)
        zone_features.append(
            {
                "id": z.id,
                "code": z.code,
                "name": z.name,
                "zone_type": z.zone_type,
                "center_lat": z.center_lat,
                "center_lng": z.center_lng,
                "polygon_geojson": json.loads(z.polygon_geojson or "{}"),
                "active_population_estimate": z.active_population_estimate,
                "estimated_demand_units": est_demand,
                "available_capacity_units": round(sup["available_headroom"], 1),
                "open_outlets": sup["open_outlets"],
                "hotspot_intensity": hotspot_score,
                "is_demo_data": z.is_demo_data,
            }
        )

    return {
        "campus": _serialize_campus(campus),
        "data_disclaimer": "DEMO DATA · Sample geospatial coordinates until verified by an authorized campus administrator." if campus.is_demo_data else "Admin-configured campus layout.",
        "boundaries": [
            {
                "id": b.id,
                "name": b.name,
                "polygon_geojson": json.loads(b.polygon_geojson),
                "source_label": b.source_label,
                "verified": b.verified,
            }
            for b in boundaries
        ],
        "zones": zone_features,
        "buildings": [
            {
                "id": b.id,
                "zone_id": b.zone_id,
                "name": b.name,
                "building_type": b.building_type,
                "floors": b.floors,
                "capacity_estimate": b.capacity_estimate,
                "lat": b.lat,
                "lng": b.lng,
                "access_notes": b.access_notes,
                "verification_status": b.verification_status,
                "is_demo_data": b.is_demo_data,
            }
            for b in buildings
        ],
        "gates": [
            {
                "id": g.id,
                "zone_id": g.zone_id,
                "name": g.name,
                "gate_code": g.gate_code,
                "lat": g.lat,
                "lng": g.lng,
                "accessibility_status": g.accessibility_status,
                "vehicle_allowed": g.vehicle_allowed,
                "delivery_handover_allowed": g.delivery_handover_allowed,
                "operating_hours_note": g.operating_hours_note,
                "verification_status": g.verification_status,
                "is_demo_data": g.is_demo_data,
            }
            for g in gates
        ],
        "access_rules": [
            {
                "id": r.id,
                "gate_id": r.gate_id,
                "zone_id": r.zone_id,
                "title": r.title,
                "rule_type": r.rule_type,
                "description": r.description,
                "start_time": r.start_time,
                "end_time": r.end_time,
                "severity": r.severity,
                "source_type": r.source_type,
            }
            for r in rules
        ],
        "restaurants": [
            {
                "id": rst.id,
                "zone_id": rst.zone_id,
                "name": rst.name,
                "outlet_type": rst.outlet_type,
                "cuisine_summary": rst.cuisine_summary,
                "address_note": rst.address_note,
                "lat": rst.lat,
                "lng": rst.lng,
                "delivery_radius_m": rst.delivery_radius_m,
                "coverage_geojson": json.loads(rst.coverage_geojson or "{}"),
                "operating_status": rst.operating_status,
                "avg_prep_minutes": rst.avg_prep_minutes,
                "verification_status": rst.verification_status,
                "is_demo_data": rst.is_demo_data,
                "capacity": {
                    "max_orders_per_hour": capacities[rst.id].max_orders_per_hour,
                    "active_orders_per_hour": capacities[rst.id].active_orders_per_hour,
                    "current_prep_minutes": capacities[rst.id].current_prep_minutes,
                    "kitchen_load_pct": capacities[rst.id].kitchen_load_pct,
                    "capacity_status": capacities[rst.id].capacity_status,
                }
                if rst.id in capacities
                else None,
                "availability": avail_by_rst.get(rst.id, []),
            }
            for rst in restaurants
        ],
        "recent_reports": [
            {
                "id": rpt.id,
                "zone_id": rpt.zone_id,
                "restaurant_id": rpt.restaurant_id,
                "report_type": rpt.report_type,
                "title": rpt.title,
                "reported_status": rpt.reported_status,
                "moderation_status": rpt.moderation_status,
                "created_at": rpt.created_at.isoformat(),
            }
            for rpt in recent_reports
        ],
    }
