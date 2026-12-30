"""Campus Delivery Intelligence routes (/api/v1/delivery)."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    CurrentUserContext,
    assert_campus_tenant_access,
    get_current_user,
    write_audit_log,
)
from app.db.session import get_db
from app.models.campus import Campus, CampusAccessRule, CampusGate, CampusZone
from app.models.operations import DeliveryIssue, DeliveryZone
from app.schemas.common import DeliveryIssueCreateRequest
from app.services.intelligence_engine import AlertAndInsightService


router = APIRouter(prefix="/api/v1/delivery", tags=["Campus Delivery Intelligence"])


@router.get("/zones")
def get_delivery_zones(campus_id: str, db: Session = Depends(get_db)):
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")

    dzones = db.scalars(select(DeliveryZone).where(DeliveryZone.campus_id == campus_id)).all()
    gates = {g.id: g for g in db.scalars(select(CampusGate).where(CampusGate.campus_id == campus_id)).all()}
    zones = {z.id: z for z in db.scalars(select(CampusZone).where(CampusZone.campus_id == campus_id)).all()}
    rules = db.scalars(
        select(CampusAccessRule).where(CampusAccessRule.campus_id == campus_id, CampusAccessRule.is_active.is_(True))
    ).all()

    return {
        "campus_id": campus_id,
        "disclaimer": "SIMULATED DELIVERY OPERATIONS · Not a live Swiggy partner dispatch feed.",
        "delivery_zones": [
            {
                "id": d.id,
                "zone_id": d.zone_id,
                "zone_name": zones[d.zone_id].name if d.zone_id in zones else d.zone_id,
                "primary_gate_id": d.primary_gate_id,
                "gate_name": gates[d.primary_gate_id].name if d.primary_gate_id in gates else None,
                "gate_accessibility": gates[d.primary_gate_id].accessibility_status if d.primary_gate_id in gates else "unknown",
                "handover_point_name": d.handover_point_name,
                "handover_lat": d.handover_lat,
                "handover_lng": d.handover_lng,
                "navigation_friction_score": d.navigation_friction_score,
                "avg_handover_minutes": d.avg_handover_minutes,
                "failed_handover_rate_pct": d.failed_handover_rate_pct,
                "completed_deliveries_sample": d.completed_deliveries_sample,
                "active_restrictions_count": d.active_restrictions_count,
                "status": d.status,
                "is_simulated": d.is_simulated,
            }
            for d in dzones
        ],
        "gates": [
            {
                "id": g.id,
                "name": g.name,
                "gate_code": g.gate_code,
                "accessibility_status": g.accessibility_status,
                "vehicle_allowed": g.vehicle_allowed,
                "delivery_handover_allowed": g.delivery_handover_allowed,
                "operating_hours_note": g.operating_hours_note,
            }
            for g in gates.values()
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
    }


@router.post("/issues", status_code=status.HTTP_201_CREATED)
def report_delivery_issue(
    payload: DeliveryIssueCreateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_campus_tenant_access(ctx, payload.campus_id, write=True)
    if not db.get(Campus, payload.campus_id) or not db.get(CampusZone, payload.zone_id):
        raise HTTPException(status_code=404, detail="Campus or zone not found")

    issue = DeliveryIssue(
        campus_id=payload.campus_id,
        zone_id=payload.zone_id,
        gate_id=payload.gate_id,
        reporter_id=ctx.id,
        issue_type=payload.issue_type,
        severity=payload.severity,
        description=payload.description.strip(),
        failed_handover=payload.failed_handover,
        status="open",
        is_simulated=True,
    )
    db.add(issue)

    dz = db.scalar(
        select(DeliveryZone).where(
            DeliveryZone.campus_id == payload.campus_id,
            DeliveryZone.zone_id == payload.zone_id,
        )
    )
    if dz:
        bump = 0.08 if payload.severity == "high" else 0.04
        dz.navigation_friction_score = round(min(1.0, dz.navigation_friction_score + bump), 2)
        if payload.failed_handover:
            dz.failed_handover_rate_pct = round(min(40.0, dz.failed_handover_rate_pct + 0.6), 1)
        dz.status = (
            "high_friction"
            if dz.navigation_friction_score >= 0.6
            else ("moderate_friction" if dz.navigation_friction_score >= 0.3 else "smooth")
        )

    write_audit_log(
        db,
        actor=ctx,
        action="delivery.issue.create",
        resource_type="delivery_issue",
        resource_id=payload.issue_type,
        campus_id=payload.campus_id,
        request=request,
    )
    db.commit()
    AlertAndInsightService.sync_campus_alerts(db, payload.campus_id)
    db.refresh(issue)
    return {
        "id": issue.id,
        "issue_type": issue.issue_type,
        "severity": issue.severity,
        "status": issue.status,
        "is_simulated": issue.is_simulated,
    }


@router.get("/analytics")
def get_delivery_analytics(campus_id: str, db: Session = Depends(get_db)):
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")

    dzones = db.scalars(select(DeliveryZone).where(DeliveryZone.campus_id == campus_id)).all()
    issues = db.scalars(
        select(DeliveryIssue).where(DeliveryIssue.campus_id == campus_id).order_by(DeliveryIssue.created_at.desc())
    ).all()
    zones = {z.id: z.name for z in db.scalars(select(CampusZone).where(CampusZone.campus_id == campus_id)).all()}

    avg_friction = round(sum(d.navigation_friction_score for d in dzones) / len(dzones), 2) if dzones else 0.0
    avg_failed = round(sum(d.failed_handover_rate_pct for d in dzones) / len(dzones), 1) if dzones else 0.0
    avg_handover = round(sum(d.avg_handover_minutes for d in dzones) / len(dzones), 1) if dzones else 0.0

    return {
        "campus_id": campus_id,
        "disclaimer": "DEMO DATA · Simulated handover & friction analytics.",
        "summary": {
            "avg_navigation_friction": avg_friction,
            "avg_failed_handover_pct": avg_failed,
            "avg_handover_minutes": avg_handover,
            "open_issues_count": sum(1 for i in issues if i.status == "open"),
            "total_issues_logged": len(issues),
        },
        "zone_performance": [
            {
                "zone_id": d.zone_id,
                "zone_name": zones.get(d.zone_id, d.zone_id),
                "handover_point_name": d.handover_point_name,
                "navigation_friction_score": d.navigation_friction_score,
                "avg_handover_minutes": d.avg_handover_minutes,
                "failed_handover_rate_pct": d.failed_handover_rate_pct,
                "status": d.status,
            }
            for d in dzones
        ],
        "issues": [
            {
                "id": i.id,
                "zone_id": i.zone_id,
                "zone_name": zones.get(i.zone_id, i.zone_id),
                "gate_id": i.gate_id,
                "issue_type": i.issue_type,
                "severity": i.severity,
                "description": i.description,
                "failed_handover": i.failed_handover,
                "status": i.status,
                "is_simulated": i.is_simulated,
                "created_at": i.created_at.isoformat(),
            }
            for i in issues
        ],
    }


@router.patch("/issues/{issue_id}")
def resolve_delivery_issue(
    issue_id: str,
    status_value: str = "resolved",
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if ctx.role not in {"delivery_ops_viewer", "campus_admin", "platform_admin"}:
        raise HTTPException(status_code=403, detail="Only delivery ops or administrators can update delivery issues")
    issue = db.get(DeliveryIssue, issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail="Delivery issue not found")
    if status_value not in {"open", "acknowledged", "resolved"}:
        raise HTTPException(status_code=400, detail="Invalid issue status")
    issue.status = status_value
    if status_value == "resolved":
        issue.resolved_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": issue.id, "status": issue.status}
