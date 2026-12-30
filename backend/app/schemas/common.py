"""Pydantic request and response schemas for Swiggy CampusOS API v1."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


RoleName = Literal[
    "student",
    "restaurant_operator",
    "campus_admin",
    "delivery_ops_viewer",
    "business_analyst",
    "platform_admin",
]


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=180)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=128)
    role: RoleName = "student"
    campus_id: str | None = None


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=16)


class CampusCreateRequest(BaseModel):
    slug: str = Field(min_length=3, max_length=80, pattern=r"^[a-z0-9-]+$")
    name: str = Field(min_length=3, max_length=160)
    short_name: str = Field(min_length=2, max_length=40)
    city: str = Field(min_length=2, max_length=80)
    state: str = Field(min_length=2, max_length=80)
    center_lat: float = Field(ge=-90, le=90)
    center_lng: float = Field(ge=-180, le=180)
    zoom_level: int = Field(default=16, ge=12, le=20)
    student_population_estimate: int = Field(default=1500, ge=0, le=200000)
    is_demo_data: bool = True


class ZoneCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    zone_type: Literal["hostel_cluster", "academic_core", "mess_hub", "gate_corridor", "commercial_fringe"]
    center_lat: float = Field(ge=-90, le=90)
    center_lng: float = Field(ge=-180, le=180)
    active_population_estimate: int = Field(default=300, ge=0, le=100000)


class BuildingCreateRequest(BaseModel):
    zone_id: str | None = None
    name: str = Field(min_length=2, max_length=120)
    building_type: Literal["hostel", "academic", "mess", "admin", "library", "sports"]
    floors: int = Field(default=2, ge=1, le=30)
    capacity_estimate: int = Field(default=200, ge=0, le=50000)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    access_notes: str = Field(default="", max_length=255)


class GateCreateRequest(BaseModel):
    zone_id: str | None = None
    name: str = Field(min_length=2, max_length=120)
    gate_code: str = Field(min_length=1, max_length=24)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accessibility_status: Literal["open", "restricted", "closed", "peak_congestion"] = "open"
    vehicle_allowed: bool = True
    delivery_handover_allowed: bool = True
    operating_hours_note: str = Field(default="06:00-22:00", max_length=160)


class GateUpdateRequest(BaseModel):
    accessibility_status: Literal["open", "restricted", "closed", "peak_congestion"] | None = None
    vehicle_allowed: bool | None = None
    delivery_handover_allowed: bool | None = None
    operating_hours_note: str | None = Field(default=None, max_length=160)
    verification_status: Literal["verified", "pending", "sample_demo"] | None = None


class RestaurantCreateRequest(BaseModel):
    campus_id: str
    zone_id: str | None = None
    name: str = Field(min_length=2, max_length=140)
    outlet_type: Literal["campus_canteen", "hostel_mess", "external_partner", "cloud_kitchen", "kiosk"] = "external_partner"
    cuisine_summary: str = Field(min_length=2, max_length=180)
    address_note: str = Field(default="", max_length=255)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    delivery_radius_m: int = Field(default=1500, ge=100, le=10000)
    avg_prep_minutes: int = Field(default=18, ge=3, le=120)
    max_orders_per_hour: int = Field(default=40, ge=1, le=1000)


class RestaurantAvailabilityUpdateRequest(BaseModel):
    operating_status: Literal["open", "busy", "paused", "closed"] | None = None
    item_or_category_name: str = Field(min_length=2, max_length=140)
    category_id: str | None = None
    availability_status: Literal["available", "limited", "unavailable"]
    note: str = Field(default="", max_length=255)


class RestaurantCapacityUpdateRequest(BaseModel):
    max_orders_per_hour: int = Field(ge=1, le=2000)
    active_orders_per_hour: int = Field(ge=0, le=2000)
    current_prep_minutes: int = Field(ge=3, le=120)
    staff_available: int = Field(default=4, ge=0, le=200)
    operating_status: Literal["open", "busy", "paused", "closed"] | None = None
    notes: str = Field(default="", max_length=255)


class DemandObservationCreateRequest(BaseModel):
    campus_id: str
    zone_id: str
    category_id: str | None = None
    observed_demand_units: float = Field(ge=0, le=5000)
    active_supply_units: float = Field(ge=0, le=5000)
    source_type: Literal["observed", "simulated", "aggregated_report"] = "observed"
    weather_condition: str = Field(default="clear", max_length=40)
    temperature_c: float = Field(default=26.0, ge=-10, le=55)
    is_exam_period: bool = False
    is_event_active: bool = False
    notes: str = Field(default="", max_length=255)


class ForecastGenerateRequest(BaseModel):
    campus_id: str
    scenario: Literal[
        "baseline",
        "normal_weekday",
        "exam_week",
        "festival_day",
        "late_night_study",
        "high_attendance_event",
    ] = "baseline"
    horizon_type: Literal["hourly", "daily", "weekly"] = "hourly"


class ReportCreateRequest(BaseModel):
    campus_id: str
    zone_id: str | None = None
    restaurant_id: str | None = None
    category_id: str | None = None
    report_type: Literal[
        "outlet_open",
        "outlet_closed",
        "category_unavailable",
        "incorrect_hours",
        "access_issue",
        "mess_status",
        "campus_correction",
    ]
    title: str = Field(min_length=4, max_length=160)
    description: str = Field(min_length=8, max_length=1500)
    reported_status: str = Field(default="unavailable", max_length=40)
    ttl_hours: int = Field(default=6, ge=1, le=72)


class ReportVerifyRequest(BaseModel):
    decision: Literal["confirm", "dispute", "reject", "resolve"]
    notes: str = Field(default="", max_length=300)


class EventCreateRequest(BaseModel):
    campus_id: str
    zone_id: str | None = None
    title: str = Field(min_length=3, max_length=160)
    event_type: Literal["examination", "festival", "sports", "cultural", "hostel_reopening", "gathering"]
    description: str = Field(default="", max_length=1000)
    starts_at: datetime
    ends_at: datetime
    expected_attendance: int = Field(default=300, ge=10, le=100000)
    demand_multiplier: float = Field(default=1.35, ge=0.5, le=5.0)


class EventUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    status: Literal["scheduled", "active", "completed", "cancelled"] | None = None
    demand_multiplier: float | None = Field(default=None, ge=0.5, le=5.0)
    expected_attendance: int | None = Field(default=None, ge=10, le=100000)


class DeliveryIssueCreateRequest(BaseModel):
    campus_id: str
    zone_id: str
    gate_id: str | None = None
    issue_type: Literal[
        "gate_blocked",
        "handover_delay",
        "security_hold",
        "wrong_pin",
        "student_unreachable",
        "road_closure",
    ]
    severity: Literal["low", "medium", "high"] = "medium"
    description: str = Field(min_length=8, max_length=1000)
    failed_handover: bool = False


class TrustVerifyRequest(BaseModel):
    campus_id: str
    entity_type: Literal["restaurant", "building", "gate", "zone", "campus"]
    entity_id: str
    verification_state: Literal["verified", "needs_review", "stale", "unverified_sample"]
    verification_notes: str = Field(default="", max_length=300)


class UserRoleUpdateRequest(BaseModel):
    role: RoleName
    is_verified: bool | None = None
    is_active: bool | None = None
