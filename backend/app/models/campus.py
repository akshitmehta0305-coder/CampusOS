"""Campus geospatial twin models: campuses, boundaries, zones, buildings, gates, access rules."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.identity import new_id, utcnow


class Campus(Base):
    __tablename__ = "campuses"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("CMP-"))
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    short_name: Mapped[str] = mapped_column(String(40), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    state: Mapped[str] = mapped_column(String(80), nullable=False)
    country: Mapped[str] = mapped_column(String(60), nullable=False, default="India")
    center_lat: Mapped[float] = mapped_column(Float, nullable=False)
    center_lng: Mapped[float] = mapped_column(Float, nullable=False)
    zoom_level: Mapped[int] = mapped_column(Integer, nullable=False, default=16)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="sample_demo")
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    student_population_estimate: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    created_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    boundaries: Mapped[list["CampusBoundary"]] = relationship(back_populates="campus", cascade="all, delete-orphan")
    zones: Mapped[list["CampusZone"]] = relationship(back_populates="campus", cascade="all, delete-orphan")
    buildings: Mapped[list["CampusBuilding"]] = relationship(back_populates="campus", cascade="all, delete-orphan")
    gates: Mapped[list["CampusGate"]] = relationship(back_populates="campus", cascade="all, delete-orphan")


class CampusBoundary(Base):
    __tablename__ = "campus_boundaries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("BND-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    polygon_geojson: Mapped[str] = mapped_column(Text, nullable=False)
    source_label: Mapped[str] = mapped_column(String(64), nullable=False, default="SAMPLE DEMO BOUNDARY")
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    campus: Mapped["Campus"] = relationship(back_populates="boundaries")


class CampusZone(Base):
    __tablename__ = "campus_zones"
    __table_args__ = (
        Index("ix_campus_zones_campus_code", "campus_id", "code", unique=True),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("ZON-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone_type: Mapped[str] = mapped_column(String(40), nullable=False)
    center_lat: Mapped[float] = mapped_column(Float, nullable=False)
    center_lng: Mapped[float] = mapped_column(Float, nullable=False)
    polygon_geojson: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    active_population_estimate: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    campus: Mapped["Campus"] = relationship(back_populates="zones")


class CampusBuilding(Base):
    __tablename__ = "campus_buildings"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("BLD-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[str | None] = mapped_column(ForeignKey("campus_zones.id", ondelete="SET NULL"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    building_type: Mapped[str] = mapped_column(String(40), nullable=False)
    floors: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    capacity_estimate: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    access_notes: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="sample_demo")
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    campus: Mapped["Campus"] = relationship(back_populates="buildings")


class CampusGate(Base):
    __tablename__ = "campus_gates"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("GAT-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[str | None] = mapped_column(ForeignKey("campus_zones.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    gate_code: Mapped[str] = mapped_column(String(24), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    accessibility_status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    vehicle_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    delivery_handover_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    operating_hours_note: Mapped[str] = mapped_column(String(160), nullable=False, default="06:00–22:00 (sample)")
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="sample_demo")
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    campus: Mapped["Campus"] = relationship(back_populates="gates")


class CampusAccessRule(Base):
    __tablename__ = "campus_access_rules"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("ACR-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    gate_id: Mapped[str | None] = mapped_column(ForeignKey("campus_gates.id", ondelete="SET NULL"), nullable=True)
    zone_id: Mapped[str | None] = mapped_column(ForeignKey("campus_zones.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    start_time: Mapped[str] = mapped_column(String(16), nullable=False, default="00:00")
    end_time: Mapped[str] = mapped_column(String(16), nullable=False, default="23:59")
    active_days: Mapped[str] = mapped_column(String(64), nullable=False, default="Mon-Sun")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="simulated")
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
