"""Trust verification, access rules, user/RBAC management, audit logs, and system health."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    CurrentUserContext,
    assert_campus_tenant_access,
    get_current_user,
    require_roles,
    write_audit_log,
)
from app.core.config import get_settings
from app.db.session import get_db
from app.models.campus import Campus, CampusAccessRule, CampusBuilding, CampusGate, CampusZone
from app.models.identity import AuditLog, Role, User
from app.models.operations import TrustVerification
from app.models.restaurant import Restaurant
from app.schemas.common import TrustVerifyRequest, UserRoleUpdateRequest
from app.services.ai_service import AIInsightService


router = APIRouter(prefix="/api/v1", tags=["Trust, Governance & System Health"])


class AccessRuleCreateRequest(BaseModel):
    campus_id: str
    gate_id: str | None = None
    zone_id: str | None = None
    title: str = Field(min_length=3, max_length=140)
    rule_type: str = Field(default="handover_only", max_length=40)
    description: str = Field(default="", max_length=600)
    start_time: str = Field(default="08:00", max_length=16)
    end_time: str = Field(default="22:00", max_length=16)
    severity: str = Field(default="medium", max_length=16)


@router.get("/trust")
def list_trust_verifications(campus_id: str, db: Session = Depends(get_db)):
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")

    items = db.scalars(
        select(TrustVerification)
        .where(TrustVerification.campus_id == campus_id)
        .order_by(TrustVerification.verified_at.desc())
    ).all()
    restaurants = {r.id: r.name for r in db.scalars(select(Restaurant).where(Restaurant.campus_id == campus_id)).all()}
    buildings = {b.id: b.name for b in db.scalars(select(CampusBuilding).where(CampusBuilding.campus_id == campus_id)).all()}
    gates = {g.id: g.name for g in db.scalars(select(CampusGate).where(CampusGate.campus_id == campus_id)).all()}
    zones = {z.id: z.name for z in db.scalars(select(CampusZone).where(CampusZone.campus_id == campus_id)).all()}

    def _resolve_name(etype: str, eid: str) -> str:
        if etype == "restaurant":
            return restaurants.get(eid, eid)
        if etype == "building":
            return buildings.get(eid, eid)
        if etype == "gate":
            return gates.get(eid, eid)
        if etype == "zone":
            return zones.get(eid, eid)
        return campus.short_name

    return {
        "campus_id": campus_id,
        "notice": "Trust indicators separate admin-verified facts and operator confirmations from unverified sample data or user opinions. No unsupported food safety certifications are claimed.",
        "verifications": [
            {
                "id": t.id,
                "entity_type": t.entity_type,
                "entity_id": t.entity_id,
                "entity_name": _resolve_name(t.entity_type, t.entity_id),
                "verification_state": t.verification_state,
                "freshness_hours": t.freshness_hours,
                "reliability_score": t.reliability_score,
                "confirmed_by_operator": t.confirmed_by_operator,
                "verification_notes": t.verification_notes,
                "verified_at": t.verified_at.isoformat(),
            }
            for t in items
        ],
    }


@router.post("/trust/verify", status_code=status.HTTP_200_OK)
def verify_entity_trust(
    payload: TrustVerifyRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_roles("campus_admin", "platform_admin")),
    db: Session = Depends(get_db),
):
    assert_campus_tenant_access(ctx, payload.campus_id, write=True)
    record = db.scalar(
        select(TrustVerification).where(
            TrustVerification.campus_id == payload.campus_id,
            TrustVerification.entity_type == payload.entity_type,
            TrustVerification.entity_id == payload.entity_id,
        )
    )
    now = datetime.now(timezone.utc)
    score_map = {"verified": 0.94, "needs_review": 0.65, "stale": 0.45, "unverified_sample": 0.5}
    if record:
        record.verification_state = payload.verification_state
        record.freshness_hours = 0.0
        record.reliability_score = score_map[payload.verification_state]
        record.verified_by = ctx.id
        record.verification_notes = payload.verification_notes
        record.verified_at = now
        record.expires_at = now + timedelta(days=7)
    else:
        record = TrustVerification(
            campus_id=payload.campus_id,
            entity_type=payload.entity_type,
            entity_id=payload.entity_id,
            verification_state=payload.verification_state,
            freshness_hours=0.0,
            reliability_score=score_map[payload.verification_state],
            confirmed_by_operator=False,
            verified_by=ctx.id,
            verification_notes=payload.verification_notes,
            verified_at=now,
            expires_at=now + timedelta(days=7),
        )
        db.add(record)

    if payload.entity_type == "restaurant":
        rst = db.get(Restaurant, payload.entity_id)
        if rst and rst.campus_id == payload.campus_id:
            rst.verification_status = "verified" if payload.verification_state == "verified" else "pending"
    elif payload.entity_type == "campus":
        cmp_obj = db.get(Campus, payload.entity_id)
        if cmp_obj:
            cmp_obj.verification_status = "verified" if payload.verification_state == "verified" else "sample_demo"

    write_audit_log(
        db,
        actor=ctx,
        action="trust.verify",
        resource_type=payload.entity_type,
        resource_id=payload.entity_id,
        campus_id=payload.campus_id,
        details={"state": payload.verification_state},
        request=request,
    )
    db.commit()
    return {"id": record.id, "verification_state": record.verification_state, "reliability_score": record.reliability_score}


@router.post("/campuses/{campus_id}/access-rules", status_code=status.HTTP_201_CREATED)
def create_access_rule(
    campus_id: str,
    payload: AccessRuleCreateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_roles("campus_admin", "platform_admin")),
    db: Session = Depends(get_db),
):
    assert_campus_tenant_access(ctx, campus_id, write=True)
    rule = CampusAccessRule(
        campus_id=campus_id,
        gate_id=payload.gate_id,
        zone_id=payload.zone_id,
        title=payload.title,
        rule_type=payload.rule_type,
        description=payload.description,
        start_time=payload.start_time,
        end_time=payload.end_time,
        severity=payload.severity,
        source_type="admin_verified",
        created_by=ctx.id,
    )
    db.add(rule)
    write_audit_log(
        db,
        actor=ctx,
        action="campus.access_rule.create",
        resource_type="campus_access_rule",
        resource_id=payload.title,
        campus_id=campus_id,
        request=request,
    )
    db.commit()
    db.refresh(rule)
    return {"id": rule.id, "title": rule.title, "severity": rule.severity}


@router.get("/admin/users")
def list_users(
    ctx: CurrentUserContext = Depends(require_roles("campus_admin", "platform_admin")),
    db: Session = Depends(get_db),
):
    stmt = select(User)
    if ctx.role == "campus_admin" and ctx.campus_id:
        stmt = stmt.where(User.campus_id == ctx.campus_id)
    users = db.scalars(stmt.order_by(User.created_at.desc())).all()
    roles = {r.id: r.name for r in db.scalars(select(Role)).all()}
    return {
        "users": [
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "role": roles.get(u.role_id, "student"),
                "campus_id": u.campus_id,
                "is_active": u.is_active,
                "is_verified": u.is_verified,
                "created_at": u.created_at.isoformat(),
            }
            for u in users
        ]
    }


@router.patch("/admin/users/{user_id}/role")
def update_user_role(
    user_id: str,
    payload: UserRoleUpdateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_roles("platform_admin")),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == ctx.id and payload.role != "platform_admin":
        raise HTTPException(status_code=409, detail="Platform administrators cannot demote their own active role")

    role = db.scalar(select(Role).where(Role.name == payload.role))
    if not role:
        raise HTTPException(status_code=400, detail="Unknown role")
    user.role_id = role.id
    if payload.is_verified is not None:
        user.is_verified = payload.is_verified
    if payload.is_active is not None:
        user.is_active = payload.is_active

    write_audit_log(
        db,
        actor=ctx,
        action="admin.user.role_update",
        resource_type="user",
        resource_id=user.id,
        details={"role": payload.role, "is_verified": user.is_verified},
        request=request,
    )
    db.commit()
    return {"id": user.id, "role": payload.role, "is_verified": user.is_verified, "is_active": user.is_active}


@router.get("/admin/audit")
def list_audit_logs(
    campus_id: str | None = None,
    ctx: CurrentUserContext = Depends(require_roles("campus_admin", "platform_admin")),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog)
    if ctx.role == "campus_admin" and ctx.campus_id:
        stmt = stmt.where(AuditLog.campus_id == ctx.campus_id)
    elif campus_id:
        stmt = stmt.where(AuditLog.campus_id == campus_id)
    logs = db.scalars(stmt.order_by(AuditLog.created_at.desc()).limit(120)).all()
    return {
        "entries": [
            {
                "id": a.id,
                "campus_id": a.campus_id,
                "actor_id": a.actor_id,
                "actor_role": a.actor_role,
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "details_json": a.details_json,
                "created_at": a.created_at.isoformat(),
            }
            for a in logs
        ]
    }


@router.get("/system/health")
def system_health(db: Session = Depends(get_db)):
    settings = get_settings()
    campuses_count = len(db.scalars(select(Campus)).all())
    return {
        "status": "healthy",
        "product": "Swiggy CampusOS",
        "disclaimer": "Independent student-built prototype. Not an official Swiggy product, endorsement, or live integration.",
        "environment": settings.env,
        "database_dialect": "sqlite" if settings.database_url.startswith("sqlite") else "postgresql",
        "campuses_registered": campuses_count,
        "demo_seed_enabled": settings.demo_seed,
        "ai_service": AIInsightService.health_status(),
        "integrations": [
            {
                "name": "Campus Intelligence Engine",
                "status": "active",
                "mode": "local_python_analytics",
                "notes": "Pandas/NumPy/Scikit-learn Ridge + transparent baseline heuristics",
            },
            {
                "name": "Geospatial Map Tiles",
                "status": "configured",
                "mode": "openstreetmap_leaflet_with_local_grid_fallback",
                "notes": "Works with OSM tiles online and renders vector GeoJSON zones/buildings offline",
            },
            {
                "name": "Swiggy Live Ordering / Partner API",
                "status": "not_connected",
                "mode": "local_demo_adapter",
                "notes": "No official Swiggy production credentials connected; uses explicitly labeled DEMO DATA",
            },
            {
                "name": "Weather API",
                "status": "not_configured" if settings.weather_provider in {"", "none"} else "configured",
                "mode": "deterministic_campus_fallback" if settings.weather_provider in {"", "none"} else settings.weather_provider,
                "notes": "App remains fully operational without external weather keys",
            },
        ],
    }
