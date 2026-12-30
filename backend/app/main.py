"""FastAPI application entry point for Swiggy CampusOS."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.db.session import Base, SessionLocal, engine
import app.models  # noqa: F401
from app.routers import admin, analytics, auth, campuses, delivery, demand, events, reports, restaurants
from app.services.seed_service import ensure_seed_data


FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_seed_data(db)
    finally:
        db.close()
    yield


settings = get_settings()
app = FastAPI(
    title="Swiggy CampusOS — Campus Food Intelligence Network API",
    version="1.0.0",
    description=(
        "Backend API for Swiggy CampusOS: Campus Twin geospatial intelligence, "
        "Hunger Forecast Engine, Demand Exchange, Delivery Intelligence, "
        "Food Availability Reporting, Event/Exam Intelligence, Trust Verification, and Executive BI. "
        "Independent student-built prototype using clearly labeled DEMO DATA."
    ),
    lifespan=lifespan,
)
app.add_middleware(GZipMiddleware, minimum_size=500)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    return response


app.include_router(auth.router)
app.include_router(campuses.router)
app.include_router(restaurants.router)
app.include_router(demand.router)
app.include_router(reports.router)
app.include_router(events.router)
app.include_router(delivery.router)
app.include_router(analytics.router)
app.include_router(admin.router)


@app.get("/api/v1/health")
def health_alias():
    return {"status": "ok", "service": "Swiggy CampusOS"}


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def serve_frontend():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return JSONResponse({"message": "Swiggy CampusOS API running. Open /docs for OpenAPI documentation."})
