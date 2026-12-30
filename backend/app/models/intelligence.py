"""Intelligence engine models: reports, demand observations, forecasts, evaluations, events, calendar."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.identity import new_id, utcnow


class CampusFoodReport(Base):
    __tablename__ = "campus_food_reports"
    __table_args__ = (
        Index("ix_food_reports_campus_status", "campus_id", "moderation_status"),
        Index("ix_food_reports_dup_key", "campus_id", "duplicate_group_key"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("RPT-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[str | None] = mapped_column(ForeignKey("campus_zones.id", ondelete="SET NULL"), nullable=True)
    restaurant_id: Mapped[str | None] = mapped_column(ForeignKey("restaurants.id", ondelete="SET NULL"), nullable=True)
    category_id: Mapped[str | None] = mapped_column(ForeignKey("food_categories.id", ondelete="SET NULL"), nullable=True)
    reporter_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    report_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reported_status: Mapped[str] = mapped_column(String(40), nullable=False, default="unavailable")
    duplicate_group_key: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    abuse_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    moderation_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class FoodReportVerification(Base):
    __tablename__ = "food_report_verifications"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("VER-"))
    report_id: Mapped[str] = mapped_column(ForeignKey("campus_food_reports.id", ondelete="CASCADE"), nullable=False, index=True)
    verifier_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    verifier_role: Mapped[str] = mapped_column(String(40), nullable=False)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    notes: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DemandObservation(Base):
    __tablename__ = "demand_observations"
    __table_args__ = (
        Index("ix_demand_obs_campus_time", "campus_id", "observed_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("OBS-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[str] = mapped_column(ForeignKey("campus_zones.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id: Mapped[str | None] = mapped_column(ForeignKey("food_categories.id", ondelete="SET NULL"), nullable=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    hour_bucket: Mapped[int] = mapped_column(Integer, nullable=False)
    observed_demand_units: Mapped[float] = mapped_column(Float, nullable=False)
    active_supply_units: Mapped[float] = mapped_column(Float, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="simulated")
    weather_condition: Mapped[str] = mapped_column(String(40), nullable=False, default="clear")
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False, default=26.0)
    is_exam_period: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_event_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DemandForecast(Base):
    __tablename__ = "demand_forecasts"
    __table_args__ = (
        Index("ix_forecasts_campus_scenario", "campus_id", "scenario", "horizon_type"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("FCT-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[str] = mapped_column(ForeignKey("campus_zones.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id: Mapped[str | None] = mapped_column(ForeignKey("food_categories.id", ondelete="SET NULL"), nullable=True)
    scenario: Mapped[str] = mapped_column(String(40), nullable=False, default="baseline")
    forecast_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    horizon_type: Mapped[str] = mapped_column(String(24), nullable=False, default="hourly")
    predicted_demand_units: Mapped[float] = mapped_column(Float, nullable=False)
    available_capacity_units: Mapped[float] = mapped_column(Float, nullable=False)
    supply_demand_gap: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    data_freshness_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    model_limitations: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ForecastEvaluation(Base):
    __tablename__ = "forecast_evaluations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("EVL-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[str | None] = mapped_column(ForeignKey("campus_zones.id", ondelete="SET NULL"), nullable=True)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    scenario: Mapped[str] = mapped_column(String(40), nullable=False, default="baseline")
    evaluated_window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    evaluated_window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    mae: Mapped[float] = mapped_column(Float, nullable=False)
    rmse: Mapped[float] = mapped_column(Float, nullable=False)
    mape_pct: Mapped[float] = mapped_column(Float, nullable=False)
    coverage_pct: Mapped[float] = mapped_column(Float, nullable=False)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CampusEvent(Base):
    __tablename__ = "campus_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("EVT-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[str | None] = mapped_column(ForeignKey("campus_zones.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expected_attendance: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    demand_multiplier: Mapped[float] = mapped_column(Float, nullable=False, default=1.25)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="scheduled")
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="simulated")
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AcademicCalendar(Base):
    __tablename__ = "academic_calendar"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("CAL-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    term_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phase_type: Mapped[str] = mapped_column(String(40), nullable=False)
    start_date: Mapped[str] = mapped_column(String(20), nullable=False)
    end_date: Mapped[str] = mapped_column(String(20), nullable=False)
    late_night_demand_factor: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    notes: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
