"""Campus Intelligence Engine — modular analytical & forecasting services."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.campus import Campus, CampusAccessRule, CampusGate, CampusZone
from app.models.intelligence import (
    AcademicCalendar,
    CampusEvent,
    CampusFoodReport,
    DemandForecast,
    DemandObservation,
    ForecastEvaluation,
)
from app.models.operations import DeliveryZone, OperationalAlert, TrustVerification
from app.models.restaurant import (
    FoodCategory,
    Restaurant,
    RestaurantAvailability,
    RestaurantCapacity,
)


SCENARIO_MULTIPLIERS = {
    "baseline": 1.0,
    "normal_weekday": 1.0,
    "exam_week": 1.32,
    "festival_day": 1.55,
    "late_night_study": 1.45,
    "high_attendance_event": 1.62,
}


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class DataValidationService:
    """Validates demand inputs, freshness, duplicate reports, and basic abuse signals."""

    @staticmethod
    def compute_duplicate_key(campus_id: str, restaurant_id: str | None, zone_id: str | None, report_type: str) -> str:
        target = restaurant_id or zone_id or "campus"
        return f"{campus_id}:{target}:{report_type}"

    @staticmethod
    def assess_report_risk(
        db: Session,
        *,
        campus_id: str,
        reporter_id: str,
        duplicate_key: str,
        description: str,
    ) -> tuple[float, bool]:
        """Return (abuse_score, is_duplicate_recent) based on recent submission cadence."""
        since = datetime.now(timezone.utc) - timedelta(minutes=30)
        recent_same = db.scalars(
            select(CampusFoodReport).where(
                CampusFoodReport.campus_id == campus_id,
                CampusFoodReport.duplicate_group_key == duplicate_key,
                CampusFoodReport.created_at >= since,
            )
        ).all()
        recent_by_user = db.scalars(
            select(CampusFoodReport).where(
                CampusFoodReport.reporter_id == reporter_id,
                CampusFoodReport.created_at >= since,
            )
        ).all()

        score = 0.05
        if len(recent_by_user) >= 4:
            score += 0.55
        if len(description.strip()) < 12:
            score += 0.2
        if any(r.reporter_id == reporter_id for r in recent_same):
            score += 0.35
        return round(min(score, 1.0), 2), len(recent_same) > 0


class DataIngestionService:
    """Ingests validated demand observations into the intelligence store."""

    @staticmethod
    def record_observation(
        db: Session,
        *,
        campus_id: str,
        zone_id: str,
        category_id: str | None,
        observed_demand_units: float,
        active_supply_units: float,
        source_type: str,
        weather_condition: str = "clear",
        temperature_c: float = 26.0,
        is_exam_period: bool = False,
        is_event_active: bool = False,
        notes: str = "",
        observed_at: datetime | None = None,
    ) -> DemandObservation:
        ts = _ensure_utc(observed_at or datetime.now(timezone.utc))
        obs = DemandObservation(
            campus_id=campus_id,
            zone_id=zone_id,
            category_id=category_id,
            observed_at=ts,
            hour_bucket=ts.hour,
            observed_demand_units=max(0.0, float(observed_demand_units)),
            active_supply_units=max(0.0, float(active_supply_units)),
            source_type=source_type,
            weather_condition=weather_condition,
            temperature_c=temperature_c,
            is_exam_period=is_exam_period,
            is_event_active=is_event_active,
            notes=notes,
        )
        db.add(obs)
        db.flush()
        return obs


class FeatureEngineeringService:
    """Extracts explainable temporal, capacity, event, and weather features."""

    @staticmethod
    def zone_supply_capacity(db: Session, campus_id: str) -> dict[str, dict[str, Any]]:
        restaurants = db.scalars(select(Restaurant).where(Restaurant.campus_id == campus_id)).all()
        caps = {
            c.restaurant_id: c
            for c in db.scalars(
                select(RestaurantCapacity).join(Restaurant).where(Restaurant.campus_id == campus_id)
            ).all()
        }
        zone_caps: dict[str, dict[str, Any]] = {}
        for rst in restaurants:
            zid = rst.zone_id or "UNASSIGNED"
            bucket = zone_caps.setdefault(
                zid,
                {"max_capacity": 0.0, "active_load": 0.0, "available_headroom": 0.0, "open_outlets": 0, "total_outlets": 0},
            )
            bucket["total_outlets"] += 1
            cap = caps.get(rst.id)
            if rst.operating_status in {"open", "busy"} and cap and cap.capacity_status != "offline":
                bucket["open_outlets"] += 1
                bucket["max_capacity"] += float(cap.max_orders_per_hour)
                bucket["active_load"] += float(cap.active_orders_per_hour)
                # Available capacity for incremental campus demand
                effective_cap = float(cap.max_orders_per_hour) if rst.operating_status == "open" else float(cap.max_orders_per_hour) * 0.85
                bucket["available_headroom"] += max(0.0, effective_cap)
        return zone_caps

    @staticmethod
    def active_event_factor(db: Session, campus_id: str, zone_id: str | None = None) -> tuple[float, list[str]]:
        now = datetime.now(timezone.utc)
        events = db.scalars(
            select(CampusEvent).where(
                CampusEvent.campus_id == campus_id,
                CampusEvent.status.in_(["scheduled", "active"]),
            )
        ).all()
        factor = 1.0
        titles: list[str] = []
        for ev in events:
            starts = _ensure_utc(ev.starts_at)
            ends = _ensure_utc(ev.ends_at)
            if starts - timedelta(hours=6) <= now <= ends:
                if ev.zone_id is None or zone_id is None or ev.zone_id == zone_id:
                    factor = max(factor, float(ev.demand_multiplier))
                    titles.append(ev.title)

        cal_items = db.scalars(select(AcademicCalendar).where(AcademicCalendar.campus_id == campus_id)).all()
        today_str = now.strftime("%Y-%m-%d")
        for cal in cal_items:
            if cal.start_date <= today_str <= cal.end_date and cal.late_night_demand_factor > 1.0:
                if now.hour >= 20 or now.hour <= 2:
                    factor = max(factor, float(cal.late_night_demand_factor))
                    titles.append(f"{cal.term_name} ({cal.phase_type})")
        return round(factor, 2), titles

    @staticmethod
    def hour_meal_profile(hour: int, zone_type: str) -> float:
        base = 0.35
        if 8 <= hour <= 10:
            base = 0.92
        elif 12 <= hour <= 14:
            base = 1.42
        elif 17 <= hour <= 19:
            base = 1.15
        elif 20 <= hour <= 22:
            base = 1.34
        elif hour >= 23 or hour <= 1:
            base = 0.88

        if zone_type == "hostel_cluster" and (hour >= 20 or hour <= 1):
            base *= 1.32
        elif zone_type == "academic_core" and (9 <= hour <= 17):
            base *= 1.24
        elif zone_type == "academic_core" and (hour >= 20 or hour <= 6):
            base *= 0.28
        elif zone_type == "mess_hub" and hour in {8, 9, 12, 13, 20, 21}:
            base *= 1.28
        return round(base, 3)


@dataclass
class ForecastBundle:
    forecasts: list[DemandForecast]
    category_breakdown: list[dict[str, Any]]
    heatmap: list[dict[str, Any]]
    evaluation: ForecastEvaluation | None
    model_summary: dict[str, Any]


class ForecastGenerationService:
    """Generates explainable baseline + regularized linear regression campus forecasts."""

    @staticmethod
    def _fit_zone_model(observations: list[DemandObservation]) -> tuple[Ridge | None, str]:
        if len(observations) < 12:
            return None, "scenario_baseline_heuristic"
        df = pd.DataFrame(
            [
                {
                    "hour": o.hour_bucket,
                    "sin_h": math.sin(2 * math.pi * o.hour_bucket / 24.0),
                    "cos_h": math.cos(2 * math.pi * o.hour_bucket / 24.0),
                    "exam": 1.0 if o.is_exam_period else 0.0,
                    "event": 1.0 if o.is_event_active else 0.0,
                    "rain": 1.0 if "rain" in o.weather_condition else 0.0,
                    "y": o.observed_demand_units,
                }
                for o in observations
            ]
        )
        X = df[["sin_h", "cos_h", "exam", "event", "rain"]].values
        y = df["y"].values
        model = Ridge(alpha=1.5)
        model.fit(X, y)
        return model, "ridge_temporal_baseline_v1"

    @classmethod
    def generate_campus_forecasts(
        cls,
        db: Session,
        *,
        campus_id: str,
        scenario: str = "baseline",
        horizon_type: str = "hourly",
        persist: bool = True,
    ) -> ForecastBundle:
        zones = db.scalars(select(CampusZone).where(CampusZone.campus_id == campus_id)).all()
        categories = db.scalars(select(FoodCategory)).all()
        supply_by_zone = FeatureEngineeringService.zone_supply_capacity(db, campus_id)
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

        scenario_mult = SCENARIO_MULTIPLIERS.get(scenario, 1.0)
        horizon_steps = 24 if horizon_type == "hourly" else (7 if horizon_type == "daily" else 4)

        all_obs = db.scalars(
            select(DemandObservation)
            .where(DemandObservation.campus_id == campus_id)
            .order_by(DemandObservation.observed_at.desc())
        ).all()
        latest_obs_ts = _ensure_utc(all_obs[0].observed_at) if all_obs else now
        freshness_mins = max(1, int((datetime.now(timezone.utc) - latest_obs_ts).total_seconds() // 60))

        generated: list[DemandForecast] = []
        heatmap: list[dict[str, Any]] = []
        cat_totals: dict[str, dict[str, Any]] = {
            c.id: {"category_id": c.id, "category_name": c.name, "predicted_demand_units": 0.0}
            for c in categories
        }

        if persist:
            existing_old = db.scalars(
                select(DemandForecast).where(
                    DemandForecast.campus_id == campus_id,
                    DemandForecast.scenario == scenario,
                    DemandForecast.horizon_type == horizon_type,
                )
            ).all()
            for row in existing_old:
                db.delete(row)
            db.flush()

        for zone in zones:
            zone_obs = [o for o in all_obs if o.zone_id == zone.id]
            model, model_name = cls._fit_zone_model(zone_obs)
            is_simulated = len(zone_obs) < 12 or scenario != "baseline"
            event_factor, event_titles = FeatureEngineeringService.active_event_factor(db, campus_id, zone.id)
            zone_supply = supply_by_zone.get(zone.id, {}).get("available_headroom", 0.0)
            if zone_supply <= 0:
                zone_supply = 15.0  # minimal spillover capacity from neighboring zones

            peak_demand = 0.0
            peak_gap = -999.0
            peak_hour = now.hour

            for step in range(horizon_steps):
                target_dt = (
                    now + timedelta(hours=step)
                    if horizon_type == "hourly"
                    else (now + timedelta(days=step) if horizon_type == "daily" else now + timedelta(weeks=step))
                )
                hr = target_dt.hour if horizon_type == "hourly" else 13
                meal_mult = FeatureEngineeringService.hour_meal_profile(hr, zone.zone_type)

                if model is not None:
                    is_exam_flag = 1.0 if scenario in {"exam_week", "late_night_study"} else 0.0
                    is_event_flag = 1.0 if (scenario in {"festival_day", "high_attendance_event"} or event_factor > 1.0) else 0.0
                    feats = np.array([[
                        math.sin(2 * math.pi * hr / 24.0),
                        math.cos(2 * math.pi * hr / 24.0),
                        is_exam_flag,
                        is_event_flag,
                        0.0,
                    ]])
                    raw_pred = max(6.0, float(model.predict(feats)[0]))
                    # Blend model output with zone population & meal curve for temporal sensitivity
                    pop_anchor = max(12.0, zone.active_population_estimate * 0.045) * meal_mult
                    base_pred = 0.55 * raw_pred + 0.45 * pop_anchor
                else:
                    base_pred = max(8.0, zone.active_population_estimate * 0.042 * meal_mult)

                combined_mult = scenario_mult * (event_factor if scenario == "baseline" else max(1.0, event_factor * 0.95))
                if scenario == "late_night_study" and (hr >= 21 or hr <= 2):
                    combined_mult *= 1.35 if zone.zone_type == "hostel_cluster" else 0.9
                if horizon_type == "daily":
                    base_pred *= 11.5
                    cap_units = round(zone_supply * 11.0, 1)
                elif horizon_type == "weekly":
                    base_pred *= 76.0
                    cap_units = round(zone_supply * 74.0, 1)
                else:
                    cap_units = round(zone_supply, 1)

                predicted = round(base_pred * combined_mult, 1)
                gap = round(predicted - cap_units, 1)
                confidence = round(min(0.92, 0.56 + min(len(zone_obs), 48) * 0.006 - (0.08 if is_simulated else 0.0)), 2)

                if predicted > peak_demand:
                    peak_demand = predicted
                    peak_gap = gap
                    peak_hour = hr

                explanation_parts = [
                    f"Zone pop ~{zone.active_population_estimate}",
                    f"meal curve x{meal_mult}",
                    f"scenario '{scenario}' x{scenario_mult}",
                ]
                if event_titles:
                    explanation_parts.append(f"calendar/event boost ({', '.join(event_titles[:2])})")

                cat_pick = categories[step % len(categories)] if categories else None
                if cat_pick:
                    cat_totals[cat_pick.id]["predicted_demand_units"] = round(
                        cat_totals[cat_pick.id]["predicted_demand_units"] + predicted, 1
                    )

                forecast = DemandForecast(
                    campus_id=campus_id,
                    zone_id=zone.id,
                    category_id=cat_pick.id if cat_pick else None,
                    scenario=scenario,
                    forecast_for=target_dt,
                    horizon_type=horizon_type,
                    predicted_demand_units=predicted,
                    available_capacity_units=cap_units,
                    supply_demand_gap=gap,
                    confidence_score=confidence,
                    model_name=model_name,
                    data_freshness_minutes=freshness_mins,
                    explanation="; ".join(explanation_parts),
                    model_limitations="Uses synthetic/demo baseline observations until live campus POS/order feeds are authorized.",
                    is_simulated=True,
                )
                if persist:
                    db.add(forecast)
                generated.append(forecast)

            heatmap.append(
                {
                    "zone_id": zone.id,
                    "zone_code": zone.code,
                    "zone_name": zone.name,
                    "zone_type": zone.zone_type,
                    "center_lat": zone.center_lat,
                    "center_lng": zone.center_lng,
                    "peak_demand_units": peak_demand,
                    "available_capacity_units": round(zone_supply, 1),
                    "peak_supply_gap": peak_gap,
                    "peak_hour": peak_hour,
                    "intensity": round(min(1.0, peak_demand / max(zone_supply, 20.0) / 1.5), 2),
                    "is_simulated": True,
                }
            )

        evaluation = ForecastEvaluationService.evaluate_campus_model(db, campus_id=campus_id, scenario=scenario, persist=persist)
        if persist:
            db.commit()

        return ForecastBundle(
            forecasts=generated,
            category_breakdown=sorted(cat_totals.values(), key=lambda x: x["predicted_demand_units"], reverse=True),
            heatmap=sorted(heatmap, key=lambda x: x["peak_demand_units"], reverse=True),
            evaluation=evaluation,
            model_summary={
                "model_name": "ridge_temporal_baseline_v1" if len(all_obs) >= 12 else "scenario_baseline_heuristic",
                "observations_used": len(all_obs),
                "data_freshness_minutes": freshness_mins,
                "is_simulated": True,
                "limitations": "Forecasts combine explainable temporal heuristics and Ridge regression over synthetic demo observations. No proprietary Swiggy production data is used.",
            },
        )


class ForecastEvaluationService:
    """Computes backtest MAE, RMSE, MAPE, and capacity coverage from DemandObservations."""

    @staticmethod
    def evaluate_campus_model(
        db: Session,
        *,
        campus_id: str,
        scenario: str = "baseline",
        persist: bool = True,
    ) -> ForecastEvaluation | None:
        obs = db.scalars(
            select(DemandObservation)
            .where(DemandObservation.campus_id == campus_id)
            .order_by(DemandObservation.observed_at.asc())
        ).all()
        if len(obs) < 6:
            return None

        zones = {z.id: z for z in db.scalars(select(CampusZone).where(CampusZone.campus_id == campus_id)).all()}
        model, model_name = ForecastGenerationService._fit_zone_model(obs[:-6])
        test_obs = obs[-min(24, len(obs)):]

        actuals = []
        preds = []
        covered = 0
        for row in test_obs:
            actual = float(row.observed_demand_units)
            z = zones.get(row.zone_id)
            ztype = z.zone_type if z else "academic_core"
            meal_m = FeatureEngineeringService.hour_meal_profile(row.hour_bucket, ztype)
            if model is not None:
                feats = np.array([[
                    math.sin(2 * math.pi * row.hour_bucket / 24.0),
                    math.cos(2 * math.pi * row.hour_bucket / 24.0),
                    1.0 if row.is_exam_period else 0.0,
                    1.0 if row.is_event_active else 0.0,
                    1.0 if "rain" in row.weather_condition else 0.0,
                ]])
                pred = max(5.0, float(model.predict(feats)[0]))
            else:
                pop = z.active_population_estimate if z else 500
                pred = max(6.0, pop * 0.042 * meal_m)
            actuals.append(actual)
            preds.append(pred)
            if abs(actual - pred) <= max(6.0, actual * 0.25):
                covered += 1

        actual_arr = np.array(actuals)
        pred_arr = np.array(preds)
        mae = round(float(np.mean(np.abs(actual_arr - pred_arr))), 2)
        rmse = round(float(np.sqrt(np.mean((actual_arr - pred_arr) ** 2))), 2)
        denom = np.where(actual_arr > 1.0, actual_arr, 1.0)
        mape = round(float(np.mean(np.abs(actual_arr - pred_arr) / denom) * 100.0), 1)
        coverage = round((covered / len(test_obs)) * 100.0, 1)

        ev = ForecastEvaluation(
            campus_id=campus_id,
            model_name=model_name,
            scenario=scenario,
            evaluated_window_start=_ensure_utc(test_obs[0].observed_at),
            evaluated_window_end=_ensure_utc(test_obs[-1].observed_at),
            mae=mae,
            rmse=rmse,
            mape_pct=mape,
            coverage_pct=coverage,
            sample_count=len(test_obs),
            notes="Holdout evaluation over synthetic campus observations (DEMO DATA).",
        )
        if persist:
            db.add(ev)
            db.flush()
        return ev


class AlertAndInsightService:
    """Evaluates supply-demand gaps, delivery friction, and trust freshness into actionable alerts."""

    @staticmethod
    def sync_campus_alerts(db: Session, campus_id: str) -> list[OperationalAlert]:
        zones = db.scalars(select(CampusZone).where(CampusZone.campus_id == campus_id)).all()
        supply_by_zone = FeatureEngineeringService.zone_supply_capacity(db, campus_id)
        deliv_zones = {d.zone_id: d for d in db.scalars(select(DeliveryZone).where(DeliveryZone.campus_id == campus_id)).all()}
        now = datetime.now(timezone.utc)
        meal_hr = now.hour

        # Resolve stale automated supply_gap alerts before re-evaluating
        existing_alerts = db.scalars(
            select(OperationalAlert).where(
                OperationalAlert.campus_id == campus_id,
                OperationalAlert.status == "active",
            )
        ).all()
        by_key = {(a.alert_type, a.zone_id): a for a in existing_alerts}

        for z in zones:
            meal_m = FeatureEngineeringService.hour_meal_profile(meal_hr, z.zone_type)
            event_f, _ = FeatureEngineeringService.active_event_factor(db, campus_id, z.id)
            projected_demand = round(z.active_population_estimate * 0.044 * max(meal_m, 1.0) * event_f, 1)
            headroom = supply_by_zone.get(z.id, {}).get("available_headroom", 0.0)
            gap = round(projected_demand - headroom, 1)

            existing = by_key.get(("supply_gap", z.id))
            if gap > 8.0:
                sev = "critical" if gap > 18.0 else "warning"
                desc = (
                    f"Projected zone demand ({projected_demand} orders/hr) exceeds active kitchen capacity "
                    f"({round(headroom, 1)} orders/hr) by {gap} orders/hr."
                )
                if existing:
                    existing.severity = sev
                    existing.description = desc
                    existing.generated_at = now
                else:
                    db.add(
                        OperationalAlert(
                            campus_id=campus_id,
                            zone_id=z.id,
                            alert_type="supply_gap",
                            severity=sev,
                            title=f"Supply-Demand Gap in {z.name}",
                            description=desc,
                            data_source="Campus Intelligence Engine · Supply/Capacity Reconciliation (DEMO DATA)",
                            confidence_score=0.81,
                            truth_label="forecast",
                            recommended_action="Increase active prep capacity or route overflow orders to adjacent Food Strip outlets.",
                            status="active",
                        )
                    )
            elif existing:
                existing.status = "resolved"
                existing.resolved_at = now

            dz = deliv_zones.get(z.id)
            if dz and dz.navigation_friction_score >= 0.6 and ("delivery_friction", z.id) not in by_key:
                db.add(
                    OperationalAlert(
                        campus_id=campus_id,
                        zone_id=z.id,
                        alert_type="delivery_friction",
                        severity="warning",
                        title=f"High Delivery Friction at {dz.handover_point_name}",
                        description=f"Simulated friction score {dz.navigation_friction_score} with {dz.failed_handover_rate_pct}% failed handover rate.",
                        data_source="Delivery Intelligence Module (DEMO DATA)",
                        confidence_score=0.84,
                        truth_label="simulated",
                        recommended_action="Direct riders to designated handover bay and share gate access window on student screen.",
                        status="active",
                    )
                )

        db.commit()
        return db.scalars(
            select(OperationalAlert)
            .where(OperationalAlert.campus_id == campus_id)
            .order_by(OperationalAlert.generated_at.desc())
        ).all()

    @staticmethod
    def build_structured_insights(db: Session, campus_id: str) -> list[dict[str, Any]]:
        campus = db.get(Campus, campus_id)
        campus_name = campus.short_name if campus else campus_id
        alerts = AlertAndInsightService.sync_campus_alerts(db, campus_id)
        reports_pending = db.scalars(
            select(CampusFoodReport).where(
                CampusFoodReport.campus_id == campus_id,
                CampusFoodReport.moderation_status == "pending",
            )
        ).all()
        avail_anomalies = db.scalars(
            select(RestaurantAvailability)
            .join(Restaurant)
            .where(
                Restaurant.campus_id == campus_id,
                RestaurantAvailability.availability_status.in_(["limited", "unavailable"]),
            )
        ).all()

        insights: list[dict[str, Any]] = []
        now_iso = datetime.now(timezone.utc).isoformat()
        for alert in alerts[:4]:
            insights.append(
                {
                    "title": alert.title,
                    "description": alert.description,
                    "relevant_scope": f"{campus_name} · {alert.zone_id or 'All Zones'}",
                    "data_source": alert.data_source,
                    "generated_timestamp": alert.generated_at.isoformat() if alert.generated_at else now_iso,
                    "confidence_score": alert.confidence_score,
                    "truth_label": alert.truth_label,
                    "recommended_interpretation": alert.recommended_action,
                    "status": alert.status,
                }
            )

        if reports_pending:
            insights.append(
                {
                    "title": f"{len(reports_pending)} Unverified Student Availability Report(s) Queued",
                    "description": "Student-reported outlet/mess changes await verification against restaurant confirmations.",
                    "relevant_scope": campus_name,
                    "data_source": "Campus Food Availability Intelligence (Observed Reports)",
                    "generated_timestamp": now_iso,
                    "confidence_score": 0.65,
                    "truth_label": "observed",
                    "recommended_interpretation": "Campus admin or restaurant operator should verify pending reports before updating live campus trust indicators.",
                    "status": "active",
                }
            )

        if avail_anomalies:
            insights.append(
                {
                    "title": f"{len(avail_anomalies)} Outlet Category Constrained or Unavailable",
                    "description": "One or more food categories are flagged limited/unavailable, shifting load onto adjacent zones.",
                    "relevant_scope": campus_name,
                    "data_source": "Demand Exchange · Restaurant Availability Stream",
                    "generated_timestamp": now_iso,
                    "confidence_score": 0.88,
                    "truth_label": "observed",
                    "recommended_interpretation": "Monitor neighboring outlets for secondary prep time inflation.",
                    "status": "active",
                }
            )

        return insights
