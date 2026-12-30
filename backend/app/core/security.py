"""Security utilities: scrypt password hashing, JWT tokens, and RBAC."""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any

import jwt

from app.core.config import get_settings


ROLE_PERMISSIONS: dict[str, set[str]] = {
    "student": {
        "campus:read",
        "map:read",
        "restaurants:read",
        "reports:create",
        "reports:read",
        "events:read",
        "forecasts:read",
    },
    "restaurant_operator": {
        "campus:read",
        "map:read",
        "restaurants:read",
        "restaurants:manage_own",
        "demand:read",
        "forecasts:read",
        "events:read",
        "reports:read",
    },
    "campus_admin": {
        "campus:read",
        "campus:write",
        "map:read",
        "map:write",
        "restaurants:read",
        "restaurants:verify",
        "reports:read",
        "reports:verify",
        "events:read",
        "events:write",
        "forecasts:read",
        "forecasts:generate",
        "delivery:read",
        "delivery:write",
        "trust:write",
    },
    "delivery_ops_viewer": {
        "campus:read",
        "map:read",
        "delivery:read",
        "delivery:report",
        "restaurants:read",
        "events:read",
        "forecasts:read",
    },
    "business_analyst": {
        "campus:read",
        "map:read",
        "restaurants:read",
        "demand:read",
        "forecasts:read",
        "forecasts:generate",
        "delivery:read",
        "events:read",
        "analytics:read",
        "analytics:export",
    },
    "platform_admin": {
        "*",
    },
}


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Hash a password with scrypt and a 16-byte hex salt."""
    if not salt:
        salt = secrets.token_hex(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=16384,
        r=8,
        p=1,
        dklen=64,
    )
    return derived.hex(), salt


def verify_password(password: str, expected_hash: str, salt: str) -> bool:
    """Constant-time verification of a scrypt password hash."""
    candidate, _ = hash_password(password, salt)
    return hmac.compare_digest(candidate, expected_hash)


def hash_token(raw_token: str) -> str:
    """Hash an opaque refresh token before storing in the database."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    user_id: str,
    role: str,
    campus_id: str | None,
    expires_minutes: int | None = None,
) -> str:
    """Create a signed JWT access token."""
    settings = get_settings()
    ttl = expires_minutes or settings.access_token_expire_minutes
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "campus_id": campus_id,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate an access JWT."""
    settings = get_settings()
    payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload


def has_permission(role_name: str, permission: str) -> bool:
    """Check whether a role grants the given permission."""
    perms = ROLE_PERMISSIONS.get(role_name, set())
    return "*" in perms or permission in perms
