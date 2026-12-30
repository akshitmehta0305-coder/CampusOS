"""Mess and Campus Food Availability reporting & moderation routes (/api/v1/reports)."""
from datetime import datetime, timedelta, timezone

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
from app.models.campus import Campus, CampusZone
from app.models.intelligence import CampusFoodReport, FoodReportVerification
from app.models.operations import TrustVerification
from app.models.restaurant import Restaurant, RestaurantAvailability, RestaurantUser
from app.schemas.common import ReportCreateRequest, ReportVerifyRequest
from app.services.intelligence_engine import DataValidationService


router = APIRouter(prefix="/api/v1/reports", tags=["Availability Reporting & Moderation"])


def _expire_outdated_reports(db: Session, campus_id: str | None = None) -> None:
    now = datetime.now(timezone.utc)
    stmt = select(CampusFoodReport).where(CampusFoodReport.moderation_status == "pending")
    if campus_id:
        stmt = stmt.where(CampusFoodReport.campus_id == campus_id)
    pending = db.scalars(stmt).all()
    changed = False
    for r in pending:
        exp = r.expires_at if r.expires_at.tzinfo else r.expires_at.replace(tzinfo=timezone.utc)
        if exp < now:
            r.moderation_status = "expired"
            changed = True
    if changed:
        db.flush()


@router.get("")
def list_reports(
    campus_id: str | None = None,
    moderation_status: str | None = None,
    report_type: str | None = None,
    db: Session = Depends(get_db),
):
    _expire_outdated_reports(db, campus_id)
    stmt = select(CampusFoodReport)
    if campus_id:
        stmt = stmt.where(CampusFoodReport.campus_id == campus_id)
    if moderation_status:
        stmt = stmt.where(CampusFoodReport.moderation_status == moderation_status)
    if report_type:
        stmt = stmt.where(CampusFoodReport.report_type == report_type)

    reports = db.scalars(stmt.order_by(CampusFoodReport.created_at.desc()).limit(100)).all()
    zones = {z.id: z.name for z in db.scalars(select(CampusZone)).all()}
    restaurants = {r.id: r.name for r in db.scalars(select(Restaurant)).all()}
    verifications = db.scalars(select(FoodReportVerification)).all()
    ver_by_report: dict[str, list[dict]] = {}
    for v in verifications:
        ver_by_report.setdefault(v.report_id, []).append(
            {
                "decision": v.decision,
                "verifier_role": v.verifier_role,
                "notes": v.notes,
                "created_at": v.created_at.isoformat(),
            }
        )

    db.commit()
    return {
        "reports": [
            {
                "id": r.id,
                "campus_id": r.campus_id,
                "zone_id": r.zone_id,
                "zone_name": zones.get(r.zone_id, ""),
                "restaurant_id": r.restaurant_id,
                "restaurant_name": restaurants.get(r.restaurant_id, ""),
                "report_type": r.report_type,
                "title": r.title,
                "description": r.description,
                "reported_status": r.reported_status,
                "source_label": "Student-Reported (Unconfirmed)" if r.moderation_status == "pending" else f"Student-Reported ({r.moderation_status})",
                "duplicate_group_key": r.duplicate_group_key,
                "abuse_score": r.abuse_score,
                "moderation_status": r.moderation_status,
                "expires_at": r.expires_at.isoformat(),
                "is_demo_data": r.is_demo_data,
                "created_at": r.created_at.isoformat(),
                "verifications": ver_by_report.get(r.id, []),
            }
            for r in reports
        ]
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportCreateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_campus_tenant_access(ctx, payload.campus_id, write=True)
    campus = db.get(Campus, payload.campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")

    dup_key = DataValidationService.compute_duplicate_key(
        payload.campus_id, payload.restaurant_id, payload.zone_id, payload.report_type
    )
    abuse_score, is_dup = DataValidationService.assess_report_risk(
        db,
        campus_id=payload.campus_id,
        reporter_id=ctx.id,
        duplicate_key=dup_key,
        description=payload.description,
    )
    if abuse_score >= 0.85:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Abuse prevention triggered: too many rapid or duplicate reports submitted.",
        )

    now = datetime.now(timezone.utc)
    report = CampusFoodReport(
        campus_id=payload.campus_id,
        zone_id=payload.zone_id,
        restaurant_id=payload.restaurant_id,
        category_id=payload.category_id,
        reporter_id=ctx.id,
        report_type=payload.report_type,
        title=payload.title.strip(),
        description=payload.description.strip(),
        reported_status=payload.reported_status,
        duplicate_group_key=dup_key,
        abuse_score=abuse_score,
        moderation_status="pending",
        expires_at=now + timedelta(hours=payload.ttl_hours),
        is_demo_data=campus.is_demo_data,
    )
    db.add(report)
    db.flush()

    if payload.restaurant_id:
        rst = db.get(Restaurant, payload.restaurant_id)
        if rst and rst.campus_id == payload.campus_id:
            db.add(
                RestaurantAvailability(
                    restaurant_id=rst.id,
                    category_id=payload.category_id,
                    item_or_category_name=payload.title.strip()[:120],
                    availability_status="unavailable" if payload.reported_status in {"closed", "unavailable"} else "limited",
                    source_type="student_reported",
                    note="Unconfirmed student report pending moderation",
                    expires_at=now + timedelta(hours=payload.ttl_hours),
                    updated_by=ctx.id,
                )
            )

    write_audit_log(
        db,
        actor=ctx,
        action="report.create",
        resource_type="campus_food_report",
        resource_id=report.id,
        campus_id=payload.campus_id,
        details={"duplicate_recent": is_dup, "abuse_score": abuse_score},
        request=request,
    )
    db.commit()
    return {
        "id": report.id,
        "moderation_status": report.moderation_status,
        "duplicate_detected": is_dup,
        "abuse_score": abuse_score,
        "expires_at": report.expires_at.isoformat(),
    }


@router.patch("/{report_id}/verify")
def verify_report(
    report_id: str,
    payload: ReportVerifyRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.get(CampusFoodReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    allowed = ctx.role in {"campus_admin", "platform_admin"}
    if ctx.role == "restaurant_operator" and report.restaurant_id:
        link = db.scalar(
            select(RestaurantUser).where(
                RestaurantUser.restaurant_id == report.restaurant_id,
                RestaurantUser.user_id == ctx.id,
            )
        )
        allowed = link is not None
    if not allowed:
        raise HTTPException(status_code=403, detail="Only campus admins, platform admins, or the owning operator may verify this report")

    assert_campus_tenant_access(ctx, report.campus_id, write=True)

    decision_to_status = {
        "confirm": "verified",
        "dispute": "disputed",
        "reject": "rejected",
        "resolve": "verified",
    }
    report.moderation_status = decision_to_status[payload.decision]
    db.add(
        FoodReportVerification(
            report_id=report.id,
            verifier_id=ctx.id,
            verifier_role=ctx.role,
            decision=payload.decision,
            notes=payload.notes,
        )
    )

    if report.restaurant_id:
        trust = db.scalar(
            select(TrustVerification).where(
                TrustVerification.entity_type == "restaurant",
                TrustVerification.entity_id == report.restaurant_id,
            )
        )
        if trust:
            trust.verification_state = "needs_review" if payload.decision == "confirm" else "verified"
            trust.freshness_hours = 0.2
            trust.verified_by = ctx.id
            trust.verification_notes = f"Updated after report {report.id} ({payload.decision})"

    write_audit_log(
        db,
        actor=ctx,
        action="report.verify",
        resource_type="campus_food_report",
        resource_id=report.id,
        campus_id=report.campus_id,
        details={"decision": payload.decision},
        request=request,
    )
    db.commit()
    return {"id": report.id, "moderation_status": report.moderation_status}
