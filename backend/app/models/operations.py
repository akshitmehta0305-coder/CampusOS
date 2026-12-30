"""Delivery, operational alerts, trust verifications, and BI snapshot models."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.identity import new_id, utcnow


class DeliveryZone(Base):
    __tablename__ = "delivery_zones"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("DLZ-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[str] = mapped_column(ForeignKey("campus_zones.id", ondelete="CASCADE"), nullable=False, index=True)
    primary_gate_id: Mapped[str | None] = mapped_column(ForeignKey("campus_gates.id", ondelete="SET NULL"), nullable=True)
    handover_point_name: Mapped[str] = mapped_column(String(140), nullable=False)
    handover_lat: Mapped[float] = mapped_column(Float, nullable=False)
    handover_lng: Mapped[float] = mapped_column(Float, nullable=False)
    navigation_friction_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.25)
    avg_handover_minutes: Mapped[float] = mapped_column(Float, nullable=False, default=5.5)
    failed_handover_rate_pct: Mapped[float] = mapped_column(Float, nullable=False, default=3.2)
    completed_deliveries_sample: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_restrictions_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="smooth")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class DeliveryIssue(Base):
    __tablename__ = "delivery_issues"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("DLI-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[str] = mapped_column(ForeignKey("campus_zones.id", ondelete="CASCADE"), nullable=False, index=True)
    gate_id: Mapped[str | None] = mapped_column(ForeignKey("campus_gates.id", ondelete="SET NULL"), nullable=True)
    reporter_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    issue_type: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    failed_handover: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OperationalAlert(Base):
    __tablename__ = "operational_alerts"
    __table_args__ = (
        Index("ix_alerts_campus_status", "campus_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("ALT-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[str | None] = mapped_column(ForeignKey("campus_zones.id", ondelete="SET NULL"), nullable=True)
    restaurant_id: Mapped[str | None] = mapped_column(ForeignKey("restaurants.id", ondelete="SET NULL"), nullable=True)
    alert_type: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="warning")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    data_source: Mapped[str] = mapped_column(String(120), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.75)
    truth_label: Mapped[str] = mapped_column(String(24), nullable=False, default="forecast")
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TrustVerification(Base):
    __tablename__ = "trust_verifications"
    __table_args__ = (
        Index("ix_trust_entity", "campus_id", "entity_type", "entity_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("TRS-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(32), nullable=False)
    verification_state: Mapped[str] = mapped_column(String(32), nullable=False, default="unverified_sample")
    freshness_hours: Mapped[float] = mapped_column(Float, nullable=False, default=24.0)
    reliability_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.6)
    confirmed_by_operator: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verified_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verification_notes: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AnalyticsSnapshot(Base):
    __tablename__ = "analytics_snapshots"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("SNP-"))
    campus_id: Mapped[str | None] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=True, index=True)
    snapshot_date: Mapped[str] = mapped_column(String(20), nullable=False)
    period_type: Mapped[str] = mapped_column(String(20), nullable=False, default="daily")
    active_students_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    participating_restaurants_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    forecast_coverage_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    forecast_accuracy_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    availability_mismatch_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    capacity_utilization_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    delivery_issue_rate_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    failed_handovers_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    completed_orders_sample: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    repeat_usage_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
