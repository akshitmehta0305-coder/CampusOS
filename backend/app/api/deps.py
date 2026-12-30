"""FastAPI dependencies for authentication, RBAC, tenant isolation, and auditing."""
from datetime import datetime, timezone
import json
from typing import Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from app.core.security import decode_access_token, has_permission
from app.db.session import get_db
from app.models.identity import AuditLog, Role, User


bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUserContext:
    """Authenticated user context attached to request handlers."""

    def __init__(self, user: User, role_name: str):
        self.user = user
        self.id = user.id
        self.email = user.email
        self.full_name = user.full_name
        self.role = role_name
        self.campus_id = user.campus_id
        self.is_verified = user.is_verified


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentUserContext:
    """Validate Bearer JWT and return the active user + role."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
        ) from exc

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive or missing")

    role = db.get(Role, user.role_id)
    role_name = role.name if role else "student"
    return CurrentUserContext(user=user, role_name=role_name)


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentUserContext | None:
    if credentials is None or not credentials.credentials:
        return None
    try:
        return get_current_user(credentials, db)
    except HTTPException:
        return None


def require_permission(permission: str) -> Callable[[CurrentUserContext], CurrentUserContext]:
    """Dependency enforcing fine-grained RBAC permission."""

    def _checker(ctx: CurrentUserContext = Depends(get_current_user)) -> CurrentUserContext:
        if not has_permission(ctx.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ctx.role}' lacks permission '{permission}'",
            )
        return ctx

    return _checker


def require_roles(*allowed_roles: str) -> Callable[[CurrentUserContext], CurrentUserContext]:
    """Dependency enforcing explicit role membership."""

    def _checker(ctx: CurrentUserContext = Depends(get_current_user)) -> CurrentUserContext:
        if ctx.role not in allowed_roles and ctx.role != "platform_admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {', '.join(allowed_roles)}",
            )
        return ctx

    return _checker


def assert_campus_tenant_access(ctx: CurrentUserContext, campus_id: str, *, write: bool = False) -> None:
    """Ensure campus-scoped users only mutate or access authorized campus resources."""
    if ctx.role in {"platform_admin", "business_analyst"}:
        if write and ctx.role == "business_analyst":
            raise HTTPException(status_code=403, detail="Business analysts have read-only aggregated access")
        return
    if write and ctx.role == "campus_admin" and ctx.campus_id and ctx.campus_id != campus_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Campus administrator is not authorized for this campus tenant",
        )
    if ctx.role == "student" and ctx.campus_id and ctx.campus_id != campus_id and write:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students may only submit reports for their enrolled campus",
        )


def write_audit_log(
    db: Session,
    *,
    actor: CurrentUserContext | None,
    action: str,
    resource_type: str,
    resource_id: str = "",
    campus_id: str | None = None,
    details: dict | None = None,
    request: Request | None = None,
) -> None:
    """Append an immutable audit log entry."""
    ip = request.client.host if request and request.client else "127.0.0.1"
    entry = AuditLog(
        campus_id=campus_id or (actor.campus_id if actor else None),
        actor_id=actor.id if actor else None,
        actor_role=actor.role if actor else "system",
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details_json=json.dumps(details or {}, default=str),
        ip_address=ip,
        created_at=datetime.now(timezone.utc),
    )
    db.add(entry)
