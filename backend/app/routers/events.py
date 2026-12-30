"""Campus events, academic calendar, and scenario comparison routes (/api/v1/events)."""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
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
from app.models.intelligence import AcademicCalendar, CampusEvent
from app.schemas.common import EventCreateRequest, EventUpdateRequest
from app.services.intelligence_engine import ForecastGenerationService, SCENARIO_MULTIPLIERS


router = APIRouter(prefix="/api/v1/events", tags=["Event & Exam Intelligence"])


class CalendarCreateRequest(BaseModel):
    campus_id: str
    term_name: str = Field(min_length=3, max_length=120)
    phase_type: str = Field(min_length=3, max_length=40)
    start_date: str = Field(min_length=8, max_length=20)
    end_date: str = Field(min_length=8, max_length=20)
    late_night_demand_factor: float = Field(default=1.25, ge=0.5, le=3.0)
    notes: str = Field(default="", max_length=300)


@router.get("")
def list_events_and_scenarios(campus_id: str, db: Session = Depends(get_db)):
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")

    events = db.scalars(
        select(CampusEvent).where(CampusEvent.campus_id == campus_id).order_by(CampusEvent.starts_at.asc())
    ).all()
    calendar_items = db.scalars(
        select(AcademicCalendar).where(AcademicCalendar.campus_id == campus_id).order_by(AcademicCalendar.start_date.asc())
    ).all()
    zones = {z.id: z.name for z in db.scalars(select(CampusZone).where(CampusZone.campus_id == campus_id)).all()}

    scenarios = []
    for scenario_key in ["normal_weekday", "exam_week", "festival_day", "late_night_study", "high_attendance_event"]:
        bundle = ForecastGenerationService.generate_campus_forecasts(
            db, campus_id=campus_id, scenario=scenario_key, horizon_type="hourly", persist=False
        )
        peak_zone = bundle.heatmap[0] if bundle.heatmap else None
        total_peak = round(sum(z["peak_demand_units"] for z in bundle.heatmap), 1)
        total_cap = round(sum(z["available_capacity_units"] for z in bundle.heatmap), 1)
        scenarios.append(
            {
                "scenario": scenario_key,
                "multiplier": SCENARIO_MULTIPLIERS[scenario_key],
                "total_peak_demand_units": total_peak,
                "total_available_capacity_units": total_cap,
                "net_campus_gap": round(total_peak - total_cap, 1),
                "hottest_zone": peak_zone["zone_name"] if peak_zone else "N/A",
                "is_simulated": True,
            }
        )

    return {
        "campus_id": campus_id,
        "events": [
            {
                "id": e.id,
                "zone_id": e.zone_id,
                "zone_name": zones.get(e.zone_id, "All Zones"),
                "title": e.title,
                "event_type": e.event_type,
                "description": e.description,
                "starts_at": e.starts_at.isoformat(),
                "ends_at": e.ends_at.isoformat(),
                "expected_attendance": e.expected_attendance,
                "demand_multiplier": e.demand_multiplier,
                "status": e.status,
                "source_type": e.source_type,
            }
            for e in events
        ],
        "academic_calendar": [
            {
                "id": c.id,
                "term_name": c.term_name,
                "phase_type": c.phase_type,
                "start_date": c.start_date,
                "end_date": c.end_date,
                "late_night_demand_factor": c.late_night_demand_factor,
                "notes": c.notes,
            }
            for c in calendar_items
        ],
        "scenario_comparisons": scenarios,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if ctx.role not in {"campus_admin", "platform_admin"}:
        raise HTTPException(status_code=403, detail="Only campus or platform administrators may add official events")
    assert_campus_tenant_access(ctx, payload.campus_id, write=True)
    if payload.ends_at <= payload.starts_at:
        raise HTTPException(status_code=400, detail="Event end time must be after start time")

    ev = CampusEvent(
        campus_id=payload.campus_id,
        zone_id=payload.zone_id,
        title=payload.title.strip(),
        event_type=payload.event_type,
        description=payload.description.strip(),
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        expected_attendance=payload.expected_attendance,
        demand_multiplier=payload.demand_multiplier,
        status="scheduled",
        source_type="admin_entered",
        created_by=ctx.id,
    )
    db.add(ev)
    write_audit_log(
        db,
        actor=ctx,
        action="event.create",
        resource_type="campus_event",
        resource_id=payload.title,
        campus_id=payload.campus_id,
        request=request,
    )
    db.commit()
    db.refresh(ev)
    return {"id": ev.id, "title": ev.title, "event_type": ev.event_type, "demand_multiplier": ev.demand_multiplier}


@router.patch("/{event_id}")
def update_event(
    event_id: str,
    payload: EventUpdateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if ctx.role not in {"campus_admin", "platform_admin"}:
        raise HTTPException(status_code=403, detail="Only administrators may modify events")
    ev = db.get(CampusEvent, event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Event not found")
    assert_campus_tenant_access(ctx, ev.campus_id, write=True)

    if payload.title is not None:
        ev.title = payload.title
    if payload.status is not None:
        ev.status = payload.status
    if payload.demand_multiplier is not None:
        ev.demand_multiplier = payload.demand_multiplier
    if payload.expected_attendance is not None:
        ev.expected_attendance = payload.expected_attendance

    write_audit_log(
        db,
        actor=ctx,
        action="event.update",
        resource_type="campus_event",
        resource_id=ev.id,
        campus_id=ev.campus_id,
        request=request,
    )
    db.commit()
    return {"id": ev.id, "status": ev.status, "demand_multiplier": ev.demand_multiplier}


@router.post("/calendar", status_code=status.HTTP_201_CREATED)
def create_calendar_entry(
    payload: CalendarCreateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if ctx.role not in {"campus_admin", "platform_admin"}:
        raise HTTPException(status_code=403, detail="Only administrators may update the academic calendar")
    assert_campus_tenant_access(ctx, payload.campus_id, write=True)
    cal = AcademicCalendar(
        campus_id=payload.campus_id,
        term_name=payload.term_name,
        phase_type=payload.phase_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        late_night_demand_factor=payload.late_night_demand_factor,
        notes=payload.notes,
        created_by=ctx.id,
    )
    db.add(cal)
    write_audit_log(
        db,
        actor=ctx,
        action="calendar.create",
        resource_type="academic_calendar",
        resource_id=payload.term_name,
        campus_id=payload.campus_id,
        request=request,
    )
    db.commit()
    db.refresh(cal)
    return {"id": cal.id, "term_name": cal.term_name, "phase_type": cal.phase_type}
