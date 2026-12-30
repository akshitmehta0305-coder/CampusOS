"""Restaurant supply, capacity, availability, and category models."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.identity import new_id, utcnow


class FoodCategory(Base):
    __tablename__ = "food_categories"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("CAT-"))
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    typical_meal_window: Mapped[str] = mapped_column(String(40), nullable=False, default="all_day")
    is_veg_friendly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Restaurant(Base):
    __tablename__ = "restaurants"
    __table_args__ = (
        Index("ix_restaurants_campus_status", "campus_id", "operating_status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("RST-"))
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[str | None] = mapped_column(ForeignKey("campus_zones.id", ondelete="SET NULL"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    outlet_type: Mapped[str] = mapped_column(String(40), nullable=False, default="external_partner")
    cuisine_summary: Mapped[str] = mapped_column(String(180), nullable=False, default="Multi-cuisine")
    address_note: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    delivery_radius_m: Mapped[int] = mapped_column(Integer, nullable=False, default=1500)
    coverage_geojson: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    operating_status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    avg_prep_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=18)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="sample_demo")
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    operators: Mapped[list["RestaurantUser"]] = relationship(back_populates="restaurant", cascade="all, delete-orphan")
    operating_hours: Mapped[list["RestaurantOperatingHours"]] = relationship(back_populates="restaurant", cascade="all, delete-orphan")
    capacities: Mapped[list["RestaurantCapacity"]] = relationship(back_populates="restaurant", cascade="all, delete-orphan")
    availabilities: Mapped[list["RestaurantAvailability"]] = relationship(back_populates="restaurant", cascade="all, delete-orphan")


class RestaurantUser(Base):
    __tablename__ = "restaurant_users"
    __table_args__ = (
        Index("ix_restaurant_users_pair", "restaurant_id", "user_id", unique=True),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("RSU-"))
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    operator_role: Mapped[str] = mapped_column(String(32), nullable=False, default="owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    restaurant: Mapped["Restaurant"] = relationship(back_populates="operators")


class RestaurantOperatingHours(Base):
    __tablename__ = "restaurant_operating_hours"
    __table_args__ = (
        Index("ix_restaurant_hours_day", "restaurant_id", "day_of_week", unique=True),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("ROH-"))
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    open_time: Mapped[str] = mapped_column(String(16), nullable=False, default="08:00")
    close_time: Mapped[str] = mapped_column(String(16), nullable=False, default="23:00")
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    restaurant: Mapped["Restaurant"] = relationship(back_populates="operating_hours")


class RestaurantCapacity(Base):
    __tablename__ = "restaurant_capacity"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("RCP-"))
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True)
    max_orders_per_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=40)
    active_orders_per_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=18)
    current_prep_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=18)
    kitchen_load_pct: Mapped[float] = mapped_column(Float, nullable=False, default=45.0)
    staff_available: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    capacity_status: Mapped[str] = mapped_column(String(24), nullable=False, default="normal")
    notes: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    updated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    restaurant: Mapped["Restaurant"] = relationship(back_populates="capacities")


class RestaurantAvailability(Base):
    __tablename__ = "restaurant_availability"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("RAV-"))
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id: Mapped[str | None] = mapped_column(ForeignKey("food_categories.id", ondelete="SET NULL"), nullable=True)
    item_or_category_name: Mapped[str] = mapped_column(String(140), nullable=False)
    availability_status: Mapped[str] = mapped_column(String(24), nullable=False, default="available")
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="restaurant_confirmed")
    note: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    restaurant: Mapped["Restaurant"] = relationship(back_populates="availabilities")
