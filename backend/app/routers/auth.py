"""Authentication and session management routes (/api/v1/auth)."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import re
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, get_current_user, write_audit_log
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.db.session import get_db
from app.models.campus import Campus
from app.models.identity import Role, User, UserSession
from app.schemas.common import LoginRequest, RefreshRequest, RegisterRequest


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
_LOGIN_ATTEMPTS: dict[str, list[float]] = defaultdict(list)


def _check_login_rate(ip: str) -> None:
    now = time.time()
    recent = [t for t in _LOGIN_ATTEMPTS[ip] if now - t < 300]
    _LOGIN_ATTEMPTS[ip] = recent
    if len(recent) >= 12:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please wait a few minutes.",
        )


def _issue_tokens(db: Session, user: User, role_name: str) -> dict:
    settings = get_settings()
    access_token = create_access_token(
        user_id=user.id,
        role=role_name,
        campus_id=user.campus_id,
    )
    raw_refresh = secrets.token_urlsafe(36)
    session_row = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(session_row)
    db.flush()
    return {
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "expires_in_minutes": settings.access_token_expire_minutes,
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": role_name,
            "campus_id": user.campus_id,
            "is_verified": user.is_verified,
        },
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Enter a valid email address")

    # Prevent self-escalation to privileged governance roles on public registration
    if payload.role not in {"student", "restaurant_operator", "delivery_ops_viewer"}:
        raise HTTPException(
            status_code=403,
            detail="Public registration supports student, restaurant_operator, or delivery_ops_viewer roles. Admin roles must be provisioned by a platform administrator.",
        )

    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    role = db.scalar(select(Role).where(Role.name == payload.role))
    if not role:
        raise HTTPException(status_code=500, detail="Role catalog is not initialized")

    campus_id = payload.campus_id
    if campus_id:
        campus = db.get(Campus, campus_id)
        if not campus:
            raise HTTPException(status_code=404, detail="Selected campus not found")
    else:
        default_campus = db.scalar(select(Campus).where(Campus.slug == "dgi-greater-noida"))
        campus_id = default_campus.id if default_campus else None

    p_hash, p_salt = hash_password(payload.password)
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=p_hash,
        password_salt=p_salt,
        role_id=role.id,
        campus_id=campus_id,
        is_active=True,
        is_verified=False,
    )
    db.add(user)
    db.flush()
    tokens = _issue_tokens(db, user, role.name)
    write_audit_log(
        db,
        actor=None,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
        campus_id=campus_id,
        details={"role": role.name},
        request=request,
    )
    db.commit()
    return tokens


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "127.0.0.1"
    _check_login_rate(ip)

    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.password_hash, user.password_salt):
        _LOGIN_ATTEMPTS[ip].append(time.time())
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")

    _LOGIN_ATTEMPTS.pop(ip, None)
    role = db.get(Role, user.role_id)
    role_name = role.name if role else "student"
    tokens = _issue_tokens(db, user, role_name)
    write_audit_log(
        db,
        actor=CurrentUserContext(user, role_name),
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        request=request,
    )
    db.commit()
    return tokens


@router.post("/refresh")
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    token_digest = hash_token(payload.refresh_token)
    session_row = db.scalar(
        select(UserSession).where(
            UserSession.refresh_token_hash == token_digest,
            UserSession.revoked_at.is_(None),
        )
    )
    now = datetime.now(timezone.utc)
    if not session_row:
        raise HTTPException(status_code=401, detail="Refresh token invalid or revoked")
    expires = session_row.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < now:
        raise HTTPException(status_code=401, detail="Refresh token expired")

    user = db.get(User, session_row.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Account inactive")

    session_row.revoked_at = now
    role = db.get(Role, user.role_id)
    role_name = role.name if role else "student"
    tokens = _issue_tokens(db, user, role_name)
    db.commit()
    return tokens


@router.post("/logout")
def logout(payload: RefreshRequest, db: Session = Depends(get_db)):
    token_digest = hash_token(payload.refresh_token)
    session_row = db.scalar(select(UserSession).where(UserSession.refresh_token_hash == token_digest))
    if session_row and session_row.revoked_at is None:
        session_row.revoked_at = datetime.now(timezone.utc)
        db.commit()
    return {"ok": True}


@router.get("/me")
def me(ctx: CurrentUserContext = Depends(get_current_user)):
    return {
        "id": ctx.id,
        "email": ctx.email,
        "full_name": ctx.full_name,
        "role": ctx.role,
        "campus_id": ctx.campus_id,
        "is_verified": ctx.is_verified,
    }
