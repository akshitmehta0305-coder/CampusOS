"""Swiggy Business Intelligence executive analytics routes (/api/v1/analytics)."""
import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, require_roles
from app.db.session import get_db
from app.models.campus import Campus
from app.models.intelligence import CampusFoodReport, ForecastEvaluation
from app.models.operations import AnalyticsSnapshot, DeliveryIssue, DeliveryZone, OperationalAlert
from app.models.restaurant import Restaurant, RestaurantAvailability, RestaurantCapacity


router = APIRouter(prefix="/api/v1/analytics", tags=["Business Intelligence"])


@router.get("/overview")
def analytics_overview(
    campus_id: str | None = None,
    days: int = 7,
    ctx: CurrentUserContext = Depends(require_roles("business_analyst", "campus_admin", "platform_admin")),
    db: Session = Depends(get_db),
):
    campuses = db.scalars(select(Campus)).all()
    if campus_id:
        campuses = [c for c in campuses if c.id == campus_id]
        if not campuses:
            raise HTTPException(status_code=404, detail="Campus not found")

    campus_ids = [c.id for c in campuses]
    snaps = db.scalars(
        select(AnalyticsSnapshot)
        .where(AnalyticsSnapshot.campus_id.in_(campus_ids))
        .order_by(AnalyticsSnapshot.snapshot_date.desc())
    ).all()
    latest_by_campus: dict[str, AnalyticsSnapshot] = {}
    for s in snaps:
        if s.campus_id and s.campus_id not in latest_by_campus:
            latest_by_campus[s.campus_id] = s

    latest_list = list(latest_by_campus.values())
    restaurants = db.scalars(select(Restaurant).where(Restaurant.campus_id.in_(campus_ids))).all()
    capacities = db.scalars(
        select(RestaurantCapacity).join(Restaurant).where(Restaurant.campus_id.in_(campus_ids))
    ).all()
    deliv_zones = db.scalars(select(DeliveryZone).where(DeliveryZone.campus_id.in_(campus_ids))).all()

    total_students = sum(s.active_students_count for s in latest_list)
    avg_forecast_cov = round(sum(s.forecast_coverage_pct for s in latest_list) / len(latest_list), 1) if latest_list else 0.0
    avg_forecast_acc = round(sum(s.forecast_accuracy_pct for s in latest_list) / len(latest_list), 1) if latest_list else 0.0
    avg_mismatch = round(sum(s.availability_mismatch_pct for s in latest_list) / len(latest_list), 1) if latest_list else 0.0
    avg_util = round(sum(c.kitchen_load_pct for c in capacities) / len(capacities), 1) if capacities else 0.0
    avg_deliv_issue = round(sum(s.delivery_issue_rate_pct for s in latest_list) / len(latest_list), 1) if latest_list else 0.0
    avg_failed_handover = round(sum(d.failed_handover_rate_pct for d in deliv_zones) / len(deliv_zones), 1) if deliv_zones else 0.0
    completed_orders = sum(s.completed_orders_sample for s in latest_list)
    repeat_usage = round(sum(s.repeat_usage_pct for s in latest_list) / len(latest_list), 1) if latest_list else 0.0
    total_pop = sum(c.student_population_estimate for c in campuses)
    adoption_pct = round((total_students / max(1, total_pop)) * 100.0, 1)

    return {
        "data_label": "DEMO DATA · Aggregated synthetic indicators, not live Swiggy corporate performance",
        "filter": {"campus_id": campus_id, "days": days},
        "kpis": {
            "active_campuses": len(campuses),
            "active_participating_students": total_students,
            "participating_restaurants": len(restaurants),
            "demand_forecast_coverage_pct": avg_forecast_cov,
            "forecast_accuracy_pct": avg_forecast_acc,
            "availability_mismatch_pct": avg_mismatch,
            "restaurant_capacity_utilization_pct": avg_util,
            "delivery_issue_rate_pct": avg_deliv_issue,
            "failed_handovers_pct": avg_failed_handover,
            "completed_orders_sample": completed_orders,
            "repeat_usage_pct": repeat_usage,
            "campus_adoption_pct": adoption_pct,
        },
        "trend": [
            {
                "date": s.snapshot_date,
                "campus_id": s.campus_id,
                "active_students": s.active_students_count,
                "forecast_accuracy_pct": s.forecast_accuracy_pct,
                "capacity_utilization_pct": s.capacity_utilization_pct,
                "availability_mismatch_pct": s.availability_mismatch_pct,
                "completed_orders_sample": s.completed_orders_sample,
            }
            for s in reversed(snaps[: days * max(1, len(campuses))])
        ],
    }


@router.get("/campus")
def analytics_campus_comparison(
    ctx: CurrentUserContext = Depends(require_roles("business_analyst", "campus_admin", "platform_admin")),
    db: Session = Depends(get_db),
):
    campuses = db.scalars(select(Campus)).all()
    rows = []
    for c in campuses:
        snap = db.scalar(
            select(AnalyticsSnapshot)
            .where(AnalyticsSnapshot.campus_id == c.id)
            .order_by(AnalyticsSnapshot.snapshot_date.desc())
        )
        rst_count = len(db.scalars(select(Restaurant).where(Restaurant.campus_id == c.id)).all())
        alert_count = len(
            db.scalars(
                select(OperationalAlert).where(
                    OperationalAlert.campus_id == c.id, OperationalAlert.status == "active"
                )
            ).all()
        )
        rows.append(
            {
                "campus_id": c.id,
                "campus_name": c.short_name,
                "city": c.city,
                "verification_status": c.verification_status,
                "is_demo_data": c.is_demo_data,
                "student_population_estimate": c.student_population_estimate,
                "active_students": snap.active_students_count if snap else 0,
                "participating_restaurants": rst_count,
                "forecast_accuracy_pct": snap.forecast_accuracy_pct if snap else 0.0,
                "availability_mismatch_pct": snap.availability_mismatch_pct if snap else 0.0,
                "failed_handovers_pct": snap.failed_handovers_pct if snap else 0.0,
                "active_alerts": alert_count,
            }
        )
    return {"data_label": "DEMO DATA", "campuses": rows}


@router.get("/restaurants")
def analytics_restaurants(
    campus_id: str | None = None,
    ctx: CurrentUserContext = Depends(require_roles("business_analyst", "campus_admin", "platform_admin")),
    db: Session = Depends(get_db),
):
    stmt = select(Restaurant)
    if campus_id:
        stmt = stmt.where(Restaurant.campus_id == campus_id)
    restaurants = db.scalars(stmt).all()
    caps = {c.restaurant_id: c for c in db.scalars(select(RestaurantCapacity)).all()}
    avails = db.scalars(select(RestaurantAvailability)).all()

    items = []
    for r in restaurants:
        cap = caps.get(r.id)
        r_av = [a for a in avails if a.restaurant_id == r.id]
        unavail = sum(1 for a in r_av if a.availability_status in {"limited", "unavailable"})
        items.append(
            {
                "restaurant_id": r.id,
                "campus_id": r.campus_id,
                "name": r.name,
                "outlet_type": r.outlet_type,
                "operating_status": r.operating_status,
                "avg_prep_minutes": r.avg_prep_minutes,
                "max_orders_per_hour": cap.max_orders_per_hour if cap else 0,
                "active_orders_per_hour": cap.active_orders_per_hour if cap else 0,
                "kitchen_load_pct": cap.kitchen_load_pct if cap else 0.0,
                "capacity_status": cap.capacity_status if cap else "unknown",
                "constrained_categories": unavail,
                "is_demo_data": r.is_demo_data,
            }
        )
    return {"data_label": "DEMO DATA", "restaurants": items}


@router.get("/operations")
def analytics_operations(
    campus_id: str | None = None,
    export: str | None = None,
    ctx: CurrentUserContext = Depends(require_roles("business_analyst", "campus_admin", "platform_admin")),
    db: Session = Depends(get_db),
):
    alerts_stmt = select(OperationalAlert)
    issues_stmt = select(DeliveryIssue)
    reports_stmt = select(CampusFoodReport)
    evals_stmt = select(ForecastEvaluation)
    if campus_id:
        alerts_stmt = alerts_stmt.where(OperationalAlert.campus_id == campus_id)
        issues_stmt = issues_stmt.where(DeliveryIssue.campus_id == campus_id)
        reports_stmt = reports_stmt.where(CampusFoodReport.campus_id == campus_id)
        evals_stmt = evals_stmt.where(ForecastEvaluation.campus_id == campus_id)

    alerts = db.scalars(alerts_stmt.order_by(OperationalAlert.generated_at.desc()).limit(50)).all()
    issues = db.scalars(issues_stmt.order_by(DeliveryIssue.created_at.desc()).limit(50)).all()
    reports = db.scalars(reports_stmt.order_by(CampusFoodReport.created_at.desc()).limit(50)).all()
    evals = db.scalars(evals_stmt.order_by(ForecastEvaluation.evaluated_at.desc()).limit(20)).all()

    if export == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["campus_id", "alert_type", "severity", "title", "truth_label", "status", "generated_at"])
        for a in alerts:
            writer.writerow([a.campus_id, a.alert_type, a.severity, a.title, a.truth_label, a.status, a.generated_at.isoformat()])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="campusos-operations-demo.csv"'},
        )

    return {
        "data_label": "DEMO DATA",
        "alerts_summary": {
            "active": sum(1 for a in alerts if a.status == "active"),
            "resolved": sum(1 for a in alerts if a.status == "resolved"),
        },
        "reports_summary": {
            "total": len(reports),
            "verified": sum(1 for r in reports if r.moderation_status == "verified"),
            "pending": sum(1 for r in reports if r.moderation_status == "pending"),
            "expired": sum(1 for r in reports if r.moderation_status == "expired"),
        },
        "delivery_issues_summary": {
            "total": len(issues),
            "open": sum(1 for i in issues if i.status == "open"),
            "failed_handover_count": sum(1 for i in issues if i.failed_handover),
        },
        "recent_evaluations": [
            {
                "id": e.id,
                "campus_id": e.campus_id,
                "model_name": e.model_name,
                "scenario": e.scenario,
                "mae": e.mae,
                "rmse": e.rmse,
                "mape_pct": e.mape_pct,
                "coverage_pct": e.coverage_pct,
                "sample_count": e.sample_count,
            }
            for e in evals
        ],
    }
