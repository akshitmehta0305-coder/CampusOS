"""Restaurant supply, availability, and capacity management routes (/api/v1/restaurants)."""
from datetime import datetime, timedelta, timezone
import json
import math

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    CurrentUserContext,
    get_current_user,
    get_optional_user,
    write_audit_log,
)
from app.db.session import get_db
from app.models.campus import Campus, CampusZone
from app.models.operations import TrustVerification
from app.models.restaurant import (
    FoodCategory,
    Restaurant,
    RestaurantAvailability,
    RestaurantCapacity,
    RestaurantOperatingHours,
    RestaurantUser,
)
from app.schemas.common import (
    RestaurantAvailabilityUpdateRequest,
    RestaurantCapacityUpdateRequest,
    RestaurantCreateRequest,
)
from app.services.intelligence_engine import (
    AlertAndInsightService,
    FeatureEngineeringService,
    ForecastGenerationService,
)


router = APIRouter(prefix="/api/v1/restaurants", tags=["Demand Exchange & Restaurants"])


def _circle_geojson(lat: float, lng: float, radius_m: int) -> str:
    coords = []
    d_lat = radius_m / 111320.0
    d_lng = radius_m / (111320.0 * math.cos(math.radians(lat)))
    for i in range(19):
        ang = 2 * math.pi * i / 18
        coords.append([round(lng + d_lng * math.cos(ang), 6), round(lat + d_lat * math.sin(ang), 6)])
    return json.dumps({"type": "Polygon", "coordinates": [coords]})


def _assert_restaurant_owner(db: Session, ctx: CurrentUserContext, restaurant: Restaurant) -> None:
    if ctx.role == "platform_admin":
        return
    if ctx.role == "campus_admin" and (not ctx.campus_id or ctx.campus_id == restaurant.campus_id):
        return
    if ctx.role == "restaurant_operator":
        link = db.scalar(
            select(RestaurantUser).where(
                RestaurantUser.restaurant_id == restaurant.id,
                RestaurantUser.user_id == ctx.id,
            )
        )
        if link:
            return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are only permitted to manage restaurants assigned to your operator account",
    )


def _serialize_restaurant(db: Session, rst: Restaurant) -> dict:
    cap = db.scalar(select(RestaurantCapacity).where(RestaurantCapacity.restaurant_id == rst.id))
    avails = db.scalars(
        select(RestaurantAvailability)
        .where(RestaurantAvailability.restaurant_id == rst.id)
        .order_by(RestaurantAvailability.updated_at.desc())
    ).all()
    hours = db.scalars(
        select(RestaurantOperatingHours)
        .where(RestaurantOperatingHours.restaurant_id == rst.id)
        .order_by(RestaurantOperatingHours.day_of_week.asc())
    ).all()
    zone = db.get(CampusZone, rst.zone_id) if rst.zone_id else None
    return {
        "id": rst.id,
        "campus_id": rst.campus_id,
        "zone_id": rst.zone_id,
        "zone_name": zone.name if zone else None,
        "name": rst.name,
        "outlet_type": rst.outlet_type,
        "cuisine_summary": rst.cuisine_summary,
        "address_note": rst.address_note,
        "lat": rst.lat,
        "lng": rst.lng,
        "delivery_radius_m": rst.delivery_radius_m,
        "operating_status": rst.operating_status,
        "avg_prep_minutes": rst.avg_prep_minutes,
        "verification_status": rst.verification_status,
        "is_demo_data": rst.is_demo_data,
        "capacity": {
            "max_orders_per_hour": cap.max_orders_per_hour,
            "active_orders_per_hour": cap.active_orders_per_hour,
            "current_prep_minutes": cap.current_prep_minutes,
            "kitchen_load_pct": cap.kitchen_load_pct,
            "staff_available": cap.staff_available,
            "capacity_status": cap.capacity_status,
            "notes": cap.notes,
            "updated_at": cap.updated_at.isoformat() if cap.updated_at else None,
        }
        if cap
        else None,
        "availability": [
            {
                "id": a.id,
                "item_or_category_name": a.item_or_category_name,
                "availability_status": a.availability_status,
                "source_type": a.source_type,
                "note": a.note,
                "updated_at": a.updated_at.isoformat() if a.updated_at else None,
            }
            for a in avails
        ],
        "operating_hours": [
            {
                "day_of_week": h.day_of_week,
                "open_time": h.open_time,
                "close_time": h.close_time,
                "is_closed": h.is_closed,
            }
            for h in hours
        ],
    }


@router.get("")
def list_restaurants(
    campus_id: str | None = None,
    zone_id: str | None = None,
    mine: bool = False,
    ctx: CurrentUserContext | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    stmt = select(Restaurant)
    if campus_id:
        stmt = stmt.where(Restaurant.campus_id == campus_id)
    if zone_id:
        stmt = stmt.where(Restaurant.zone_id == zone_id)
    if mine and ctx and ctx.role == "restaurant_operator":
        owned_ids = db.scalars(
            select(RestaurantUser.restaurant_id).where(RestaurantUser.user_id == ctx.id)
        ).all()
        stmt = stmt.where(Restaurant.id.in_(owned_ids or ["__none__"]))

    restaurants = db.scalars(stmt.order_by(Restaurant.name.asc())).all()
    categories = db.scalars(select(FoodCategory)).all()
    return {
        "restaurants": [_serialize_restaurant(db, r) for r in restaurants],
        "categories": [{"id": c.id, "slug": c.slug, "name": c.name} for c in categories],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def register_restaurant(
    payload: RestaurantCreateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if ctx.role not in {"restaurant_operator", "campus_admin", "platform_admin"}:
        raise HTTPException(status_code=403, detail="Only restaurant operators or administrators can register outlets")
    campus = db.get(Campus, payload.campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")

    rst = Restaurant(
        campus_id=payload.campus_id,
        zone_id=payload.zone_id,
        name=payload.name,
        outlet_type=payload.outlet_type,
        cuisine_summary=payload.cuisine_summary,
        address_note=payload.address_note,
        lat=payload.lat,
        lng=payload.lng,
        delivery_radius_m=payload.delivery_radius_m,
        coverage_geojson=_circle_geojson(payload.lat, payload.lng, payload.delivery_radius_m),
        operating_status="open",
        avg_prep_minutes=payload.avg_prep_minutes,
        verification_status="pending" if ctx.role == "restaurant_operator" else "verified",
        is_demo_data=campus.is_demo_data,
    )
    db.add(rst)
    db.flush()

    db.add(RestaurantUser(restaurant_id=rst.id, user_id=ctx.id, operator_role="owner"))
    db.add(
        RestaurantCapacity(
            restaurant_id=rst.id,
            max_orders_per_hour=payload.max_orders_per_hour,
            active_orders_per_hour=0,
            current_prep_minutes=payload.avg_prep_minutes,
            kitchen_load_pct=0.0,
            staff_available=4,
            capacity_status="normal",
            updated_by=ctx.id,
        )
    )
    for day in range(7):
        db.add(RestaurantOperatingHours(restaurant_id=rst.id, day_of_week=day, open_time="08:30", close_time="23:00"))
    db.add(
        TrustVerification(
            campus_id=payload.campus_id,
            entity_type="restaurant",
            entity_id=rst.id,
            verification_state="needs_review" if ctx.role == "restaurant_operator" else "verified",
            freshness_hours=0.1,
            reliability_score=0.75,
            confirmed_by_operator=True,
            verified_by=ctx.id if ctx.role in {"campus_admin", "platform_admin"} else None,
            verification_notes="Newly registered outlet",
        )
    )
    write_audit_log(
        db,
        actor=ctx,
        action="restaurant.register",
        resource_type="restaurant",
        resource_id=rst.id,
        campus_id=payload.campus_id,
        request=request,
    )
    db.commit()
    return _serialize_restaurant(db, rst)


@router.get("/{restaurant_id}")
def get_restaurant(restaurant_id: str, db: Session = Depends(get_db)):
    rst = db.get(Restaurant, restaurant_id)
    if not rst:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    data = _serialize_restaurant(db, rst)
    supply_map = FeatureEngineeringService.zone_supply_capacity(db, rst.campus_id)
    data["zone_demand_context"] = supply_map.get(rst.zone_id or "", {})
    return data


@router.patch("/{restaurant_id}/availability")
def update_availability(
    restaurant_id: str,
    payload: RestaurantAvailabilityUpdateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rst = db.get(Restaurant, restaurant_id)
    if not rst:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    _assert_restaurant_owner(db, ctx, rst)

    if payload.operating_status is not None:
        rst.operating_status = payload.operating_status

    avail = db.scalar(
        select(RestaurantAvailability).where(
            RestaurantAvailability.restaurant_id == rst.id,
            RestaurantAvailability.item_or_category_name == payload.item_or_category_name,
        )
    )
    if avail:
        avail.availability_status = payload.availability_status
        avail.source_type = "restaurant_confirmed"
        avail.note = payload.note
        avail.updated_by = ctx.id
        avail.expires_at = datetime.now(timezone.utc) + timedelta(hours=12)
    else:
        avail = RestaurantAvailability(
            restaurant_id=rst.id,
            category_id=payload.category_id,
            item_or_category_name=payload.item_or_category_name,
            availability_status=payload.availability_status,
            source_type="restaurant_confirmed",
            note=payload.note,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=12),
            updated_by=ctx.id,
        )
        db.add(avail)

    # Refresh restaurant trust verification freshness
    trust = db.scalar(
        select(TrustVerification).where(
            TrustVerification.entity_type == "restaurant",
            TrustVerification.entity_id == rst.id,
        )
    )
    if trust:
        trust.freshness_hours = 0.0
        trust.confirmed_by_operator = True
        trust.verified_at = datetime.now(timezone.utc)

    write_audit_log(
        db,
        actor=ctx,
        action="restaurant.availability.update",
        resource_type="restaurant",
        resource_id=rst.id,
        campus_id=rst.campus_id,
        details={"item": payload.item_or_category_name, "status": payload.availability_status},
        request=request,
    )
    db.commit()
    AlertAndInsightService.sync_campus_alerts(db, rst.campus_id)
    return _serialize_restaurant(db, rst)


@router.patch("/{restaurant_id}/capacity")
def update_capacity(
    restaurant_id: str,
    payload: RestaurantCapacityUpdateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rst = db.get(Restaurant, restaurant_id)
    if not rst:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    _assert_restaurant_owner(db, ctx, rst)

    cap = db.scalar(select(RestaurantCapacity).where(RestaurantCapacity.restaurant_id == rst.id))
    if not cap:
        cap = RestaurantCapacity(restaurant_id=rst.id)
        db.add(cap)

    load_pct = round(min(150.0, (payload.active_orders_per_hour / max(1, payload.max_orders_per_hour)) * 100.0), 1)
    if payload.operating_status == "closed" or payload.operating_status == "paused":
        cap_status = "offline"
    elif load_pct >= 95.0:
        cap_status = "overloaded"
    elif load_pct >= 80.0:
        cap_status = "strained"
    else:
        cap_status = "normal"

    cap.max_orders_per_hour = payload.max_orders_per_hour
    cap.active_orders_per_hour = payload.active_orders_per_hour
    cap.current_prep_minutes = payload.current_prep_minutes
    cap.kitchen_load_pct = load_pct
    cap.staff_available = payload.staff_available
    cap.capacity_status = cap_status
    cap.notes = payload.notes
    cap.updated_by = ctx.id

    rst.avg_prep_minutes = payload.current_prep_minutes
    if payload.operating_status is not None:
        rst.operating_status = payload.operating_status
    elif cap_status == "normal" and rst.operating_status == "busy":
        rst.operating_status = "open"

    write_audit_log(
        db,
        actor=ctx,
        action="restaurant.capacity.update",
        resource_type="restaurant",
        resource_id=rst.id,
        campus_id=rst.campus_id,
        details={"max_orders_per_hour": payload.max_orders_per_hour, "load_pct": load_pct, "status": cap_status},
        request=request,
    )
    db.commit()

    # Recompute forecasts & alerts so Demand Exchange + Hunger Forecast stay synchronized!
    AlertAndInsightService.sync_campus_alerts(db, rst.campus_id)
    bundle = ForecastGenerationService.generate_campus_forecasts(
        db, campus_id=rst.campus_id, scenario="baseline", horizon_type="hourly", persist=True
    )
    return {
        "restaurant": _serialize_restaurant(db, rst),
        "updated_heatmap": bundle.heatmap,
    }
