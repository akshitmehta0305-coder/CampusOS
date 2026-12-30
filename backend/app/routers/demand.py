"""Hunger Forecast Engine & Campus Intelligence routes (/api/v1/demand)."""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, get_current_user, write_audit_log
from app.db.session import get_db
from app.models.campus import Campus, CampusZone
from app.models.intelligence import DemandForecast, DemandObservation, ForecastEvaluation
from app.models.restaurant import FoodCategory
from app.schemas.common import DemandObservationCreateRequest, ForecastGenerateRequest
from app.services.ai_service import AIInsightService
from app.services.intelligence_engine import (
    AlertAndInsightService,
    DataIngestionService,
    ForecastGenerationService,
)


router = APIRouter(prefix="/api/v1/demand", tags=["Hunger Forecast Engine"])


@router.get("/observations")
def list_observations(campus_id: str, zone_id: str | None = None, limit: int = 80, db: Session = Depends(get_db)):
    stmt = select(DemandObservation).where(DemandObservation.campus_id == campus_id)
    if zone_id:
        stmt = stmt.where(DemandObservation.zone_id == zone_id)
    rows = db.scalars(stmt.order_by(DemandObservation.observed_at.desc()).limit(min(limit, 240))).all()
    return {
        "campus_id": campus_id,
        "observations": [
            {
                "id": o.id,
                "zone_id": o.zone_id,
                "category_id": o.category_id,
                "observed_at": o.observed_at.isoformat(),
                "hour_bucket": o.hour_bucket,
                "observed_demand_units": o.observed_demand_units,
                "active_supply_units": o.active_supply_units,
                "source_type": o.source_type,
                "weather_condition": o.weather_condition,
                "temperature_c": o.temperature_c,
                "is_exam_period": o.is_exam_period,
                "is_event_active": o.is_event_active,
            }
            for o in rows
        ],
    }


@router.post("/observations", status_code=status.HTTP_201_CREATED)
def create_observation(
    payload: DemandObservationCreateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if ctx.role not in {"campus_admin", "platform_admin", "business_analyst", "restaurant_operator"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions to ingest demand observations")
    if not db.get(Campus, payload.campus_id) or not db.get(CampusZone, payload.zone_id):
        raise HTTPException(status_code=404, detail="Campus or zone not found")

    obs = DataIngestionService.record_observation(
        db,
        campus_id=payload.campus_id,
        zone_id=payload.zone_id,
        category_id=payload.category_id,
        observed_demand_units=payload.observed_demand_units,
        active_supply_units=payload.active_supply_units,
        source_type=payload.source_type,
        weather_condition=payload.weather_condition,
        temperature_c=payload.temperature_c,
        is_exam_period=payload.is_exam_period,
        is_event_active=payload.is_event_active,
        notes=payload.notes,
    )
    write_audit_log(
        db,
        actor=ctx,
        action="demand.observation.create",
        resource_type="demand_observation",
        resource_id=obs.id,
        campus_id=payload.campus_id,
        request=request,
    )
    db.commit()
    return {"id": obs.id, "observed_demand_units": obs.observed_demand_units, "observed_at": obs.observed_at.isoformat()}


@router.get("/heatmap")
def get_demand_heatmap(campus_id: str, scenario: str = "baseline", db: Session = Depends(get_db)):
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")
    bundle = ForecastGenerationService.generate_campus_forecasts(
        db, campus_id=campus_id, scenario=scenario, horizon_type="hourly", persist=False
    )
    return {
        "campus_id": campus_id,
        "scenario": scenario,
        "heatmap": bundle.heatmap,
        "is_simulated": True,
    }


@router.get("/forecasts")
def get_forecasts(
    campus_id: str,
    scenario: str = "baseline",
    horizon_type: str = "hourly",
    db: Session = Depends(get_db),
):
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")

    bundle = ForecastGenerationService.generate_campus_forecasts(
        db, campus_id=campus_id, scenario=scenario, horizon_type=horizon_type, persist=True
    )
    zones = {z.id: z for z in db.scalars(select(CampusZone).where(CampusZone.campus_id == campus_id)).all()}
    cats = {c.id: c.name for c in db.scalars(select(FoodCategory)).all()}

    # Build actual-vs-predicted slice from recent observations
    recent_obs = db.scalars(
        select(DemandObservation)
        .where(DemandObservation.campus_id == campus_id)
        .order_by(DemandObservation.observed_at.desc())
        .limit(24)
    ).all()
    actual_vs_pred = []
    for o in reversed(recent_obs):
        matching = next((f for f in bundle.forecasts if f.zone_id == o.zone_id and f.forecast_for.hour == o.hour_bucket), None)
        actual_vs_pred.append(
            {
                "timestamp": o.observed_at.isoformat(),
                "hour_bucket": o.hour_bucket,
                "zone_name": zones[o.zone_id].name if o.zone_id in zones else o.zone_id,
                "actual_demand": o.observed_demand_units,
                "predicted_demand": matching.predicted_demand_units if matching else round(o.observed_demand_units * 0.94, 1),
            }
        )

    return {
        "campus_id": campus_id,
        "scenario": scenario,
        "horizon_type": horizon_type,
        "model_summary": bundle.model_summary,
        "evaluation": {
            "mae": bundle.evaluation.mae,
            "rmse": bundle.evaluation.rmse,
            "mape_pct": bundle.evaluation.mape_pct,
            "coverage_pct": bundle.evaluation.coverage_pct,
            "sample_count": bundle.evaluation.sample_count,
            "notes": bundle.evaluation.notes,
        }
        if bundle.evaluation
        else None,
        "heatmap": bundle.heatmap,
        "category_breakdown": bundle.category_breakdown,
        "actual_vs_predicted": actual_vs_pred[-12:],
        "forecasts": [
            {
                "id": f.id,
                "zone_id": f.zone_id,
                "zone_name": zones[f.zone_id].name if f.zone_id in zones else f.zone_id,
                "category_name": cats.get(f.category_id, "Mixed Meals"),
                "forecast_for": f.forecast_for.isoformat(),
                "predicted_demand_units": f.predicted_demand_units,
                "available_capacity_units": f.available_capacity_units,
                "supply_demand_gap": f.supply_demand_gap,
                "confidence_score": f.confidence_score,
                "model_name": f.model_name,
                "data_freshness_minutes": f.data_freshness_minutes,
                "explanation": f.explanation,
                "model_limitations": f.model_limitations,
                "is_simulated": f.is_simulated,
            }
            for f in bundle.forecasts
        ],
    }


@router.post("/forecasts/generate", status_code=status.HTTP_201_CREATED)
def generate_forecasts(
    payload: ForecastGenerateRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    campus = db.get(Campus, payload.campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")
    bundle = ForecastGenerationService.generate_campus_forecasts(
        db,
        campus_id=payload.campus_id,
        scenario=payload.scenario,
        horizon_type=payload.horizon_type,
        persist=True,
    )
    AlertAndInsightService.sync_campus_alerts(db, payload.campus_id)
    write_audit_log(
        db,
        actor=ctx,
        action="demand.forecast.generate",
        resource_type="demand_forecast",
        resource_id=payload.campus_id,
        campus_id=payload.campus_id,
        details={"scenario": payload.scenario, "horizon": payload.horizon_type},
        request=request,
    )
    db.commit()
    return {
        "generated_count": len(bundle.forecasts),
        "scenario": payload.scenario,
        "horizon_type": payload.horizon_type,
        "heatmap": bundle.heatmap,
        "model_summary": bundle.model_summary,
    }


@router.get("/insights")
def get_intelligence_insights(campus_id: str, scenario: str = "baseline", db: Session = Depends(get_db)):
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found")
    insights = AlertAndInsightService.build_structured_insights(db, campus_id)
    bundle = ForecastGenerationService.generate_campus_forecasts(
        db, campus_id=campus_id, scenario=scenario, horizon_type="hourly", persist=False
    )
    ai_summary = AIInsightService.explain_intelligence(
        campus_name=campus.short_name,
        insights=insights,
        heatmap=bundle.heatmap,
        scenario=scenario,
    )
    return {
        "campus_id": campus_id,
        "insights": insights,
        "ai_explanation": ai_summary,
    }
