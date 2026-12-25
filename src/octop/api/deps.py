"""FastAPI Depends, JWT helpers, and auth routing."""

from __future__ import annotations

import re
import time
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, cast

from fastapi import Depends, Header, Query, Request

from octop.infra.auth.agent_access import agent_request_allowed
from octop.infra.auth.tokens import (
    PURPOSE_ACCESS,
    PURPOSE_AGENT,
    signed_token_purpose,
    token_mfa_version,
    token_password_version,
    token_purpose,
)
from octop.infra.auth.tokens import InvalidToken as InvalidToken
from octop.infra.auth.tokens import TokenExpired as TokenExpired
from octop.infra.auth.tokens import decode_token as decode_token
from octop.infra.auth.tokens import sign_token as sign_token
from octop.infra.errors import ErrorCode, OctopError
from octop.infra.extensions import extension_public_paths
from octop.infra.users.identity import tier_of
from octop.infra.users.permissions import PERMISSIONS, user_has_permission

if TYPE_CHECKING:
    from octop.infra.server import OctopServer
    from octop.infra.users.identity import User
else:
    from octop.infra.users.identity import User


# Sliding renew: when remaining life is below this fraction of configured TTL,
# middleware issues a fresh access token via ACCESS_TOKEN_RESPONSE_HEADER.
# 2/3 means a 24h token renews after about 8h of use, so a workday's last
# request still covers the next morning. A full day idle still expires.
ACCESS_TOKEN_RESPONSE_HEADER = "X-Octop-Access-Token"
# Request handlers for cacheable authenticated resources can opt out of sliding
# renewal without coupling the JWT middleware to URL patterns.
SKIP_SLIDING_RENEWAL_ATTR = "octop_skip_sliding_renewal"
_SLIDING_RENEW_REMAINING_FRACTION = 2 / 3


# Paths that bypass JWT middleware (setup wizard, health, login).
_JWT_EXEMPT_PREFIXES = (
    "/api/setup/",
    "/api/i18n/",
    "/api/connectors/oauth/callback",
    "/api/internal/mcp/",
    # Short-lived download links: the unguessable token is the credential.
    "/api/downloads/link/",
    # Read-only conversation links: the unguessable token is the credential.
    "/api/shares/",
    # External IM platform webhooks (verified by channel signature / verify_token).
    "/api/channels/webhook/",
)
_JWT_EXEMPT_EXACT = (
    "/api/health",
    "/api/health/",
    "/api/memory-mcp/codex-review",  # Checks live Memory credential and per-token model grant.
    "/api/memory-mcp/codex-config",  # Authenticated through the live Memory space token.
    "/api/auth/login",
    # Desktop shells renew an expired session here; the device token is the
    # credential and the router enforces shell-flag + loopback + digest match.
    "/api/auth/device/token",
    "/api/auth/captcha",
    "/api/auth/mfa/verify",
    "/api/auth/mfa/passkey/options",
    "/api/auth/passkey/status",
    "/api/auth/passkey/login/options",
    "/api/auth/passkey/login/verify",
    "/api/auth/oidc/status",
    "/api/auth/oidc/start",
    "/api/auth/oidc/callback",
    "/api/auth/oidc/exchange",
    "/api/auth/oauth/status",
    "/api/auth/oauth/start",
    "/api/auth/oauth/callback",
    "/api/auth/oauth/exchange",
    "/api/auth/ldap/status",
    "/api/auth/invite/validate",
    "/api/auth/invite/redeem",
    "/api/docs",
    "/api/openapi.json",
)


def is_jwt_exempt_path(path: str) -> bool:
    if path in _JWT_EXEMPT_EXACT or any(path.startswith(p) for p in _JWT_EXEMPT_PREFIXES):
        return True
    ext = extension_public_paths()
    return path in ext.exact or any(path.startswith(p) for p in ext.prefixes)


def enforce_agent_token_boundary(request: Request, server: OctopServer) -> None:
    """Refuse an ``agent`` token outside its boundary, on every route.

    Runs before the JWT exemptions: sign-in and other public routes ignore the
    bearer token, so they would otherwise accept a request the agent boundary
    forbids.
    """
    raw = extract_raw_token(
        authorization=request.headers.get("authorization"),
        access_token=request.query_params.get("access_token"),
    )
    if not raw or server.services is None:
        return
    secret = server.services.secret_repo.get("jwt")
    if secret is None or signed_token_purpose(secret, raw) != PURPOSE_AGENT:
        return
    if not agent_request_allowed(request.method, request.url.path):
        raise OctopError(ErrorCode.FORBIDDEN, "not available to agents")


_PLUGIN_UI_ASSET_PATH_RE = re.compile(r"^/api/plugins/[A-Za-z0-9][A-Za-z0-9._-]*/ui/.+")


def is_public_branding_request(request: Request) -> bool:
    return request.method == "GET" and request.url.path in (
        "/api/branding",
        "/api/branding/image",
        "/api/branding/manifest.webmanifest",
    )


def is_jwt_exempt_request(request: Request) -> bool:
    if is_public_branding_request(request):
        return True
    if request.method in ("GET", "HEAD") and _PLUGIN_UI_ASSET_PATH_RE.fullmatch(request.url.path):
        # Authenticated inside ``get_plugin_ui_asset`` via Bearer JWT or the
        # path-scoped ``octop_plugin_app_session`` HttpOnly cookie.
        return True
    return is_jwt_exempt_path(request.url.path)


def get_server(request: Request) -> OctopServer:
    server: OctopServer = request.app.state.octop_server
    if not getattr(server, "_started", False):
        raise OctopError(ErrorCode.INTERNAL_ERROR, "server not started")
    return server


def require_database(server: OctopServer) -> None:
    """Raise when the control-plane DB has not been bound yet (deferred setup)."""
    if not server.database_bound:
        raise OctopError(
            ErrorCode.SETUP_REQUIRED,
            "control-plane database not configured yet",
            status=503,
        )


def extract_raw_token(
    *,
    authorization: str | None = None,
    access_token: str | None = None,
) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    if access_token:
        return access_token
    return None


def _decode(server: OctopServer, token: str) -> dict[str, Any]:
    assert server.services is not None
    secret = server.services.secret_repo.get("jwt")
    if secret is None:
        raise OctopError(ErrorCode.INTERNAL_ERROR, "jwt secret missing")
    try:
        return decode_token(secret, token)
    except TokenExpired as exc:
        raise OctopError(ErrorCode.TOKEN_EXPIRED, "token expired") from exc
    except InvalidToken as exc:
        raise OctopError(ErrorCode.AUTH_FAILED, "invalid token") from exc


def resolve_user_from_token(
    server: OctopServer,
    token: str,
    *,
    method: str | None = None,
    path: str | None = None,
) -> User:
    """Resolve the user of an access token.

    ``agent`` tokens (minted by the ``octop_api`` tool) are accepted too, but only
    when the caller passes the request ``method`` and ``path`` and they fall inside
    :func:`octop.infra.auth.agent_access.agent_request_allowed`.
    """
    payload = _decode(server, token)
    try:
        purpose = token_purpose(payload)
    except InvalidToken as exc:
        raise OctopError(ErrorCode.AUTH_FAILED, "invalid token") from exc
    if purpose == PURPOSE_AGENT and (
        method is None or path is None or not agent_request_allowed(method, path)
    ):
        raise OctopError(ErrorCode.FORBIDDEN, "not available to agents")
    # Fail closed: only access tokens are accepted on normal API paths.
    # Missing purpose ≡ access only while the user's mfa_version is still 0.
    assert server.services is not None
    assert server.user_manager is not None
    user = server.user_manager.get_by_id(int(payload["sub"]))
    if user is None:
        raise OctopError(ErrorCode.USER_DISABLED, "user not active")
    row = server.services.user_repo.get(user.id)
    current_version = int(row.mfa_version) if row is not None else 0
    if purpose is None:
        if current_version != 0:
            raise OctopError(ErrorCode.AUTH_FAILED, "invalid token")
    elif purpose not in (PURPOSE_ACCESS, PURPOSE_AGENT):
        raise OctopError(ErrorCode.AUTH_FAILED, "invalid token")
    try:
        claim_version = token_mfa_version(payload)
        claim_password_version = token_password_version(payload)
    except InvalidToken as exc:
        raise OctopError(ErrorCode.AUTH_FAILED, "invalid token") from exc
    if claim_version != current_version:
        raise OctopError(ErrorCode.AUTH_FAILED, "invalid token")
    current_password_version = int(row.password_version) if row is not None else 0
    if claim_password_version != current_password_version:
        raise OctopError(ErrorCode.AUTH_FAILED, "invalid token")
    return user


def maybe_sliding_renew_token(server: OctopServer, token: str, user: User) -> str | None:
    """Return a fresh access token when ``token`` is past the sliding renew threshold.

    Threshold is two-thirds of ``access_token_ttl_seconds`` remaining. Active clients
    that pick up ``ACCESS_TOKEN_RESPONSE_HEADER`` stay signed in without re-login.
    """
    assert server.services is not None
    payload = _decode(server, token)
    try:
        purpose = token_purpose(payload)
    except InvalidToken as exc:
        raise OctopError(ErrorCode.AUTH_FAILED, "invalid token") from exc
    if purpose is not None and purpose != PURPOSE_ACCESS:
        return None
    if purpose is None:
        row = server.services.user_repo.get(user.id)
        if row is not None and int(row.mfa_version) != 0:
            return None
    ttl = int(server.services.config.access_token_ttl_seconds)
    remaining = int(payload["exp"]) - int(time.time())
    threshold = max(1, int(ttl * _SLIDING_RENEW_REMAINING_FRACTION))
    if remaining >= threshold:
        return None
    secret = server.services.secret_repo.get("jwt")
    if secret is None:
        raise OctopError(ErrorCode.INTERNAL_ERROR, "jwt secret missing")
    row = server.services.user_repo.get(user.id)
    mfa_version = int(row.mfa_version) if row is not None else 0
    password_version = int(row.password_version) if row is not None else 0
    return sign_token(
        secret,
        sub=user.id,
        uname=user.username,
        role=user.role,
        purpose=PURPOSE_ACCESS,
        ttl_seconds=ttl,
        mfa_version=mfa_version,
        password_version=password_version,
    )


def authenticate_request(request: Request, server: OctopServer) -> User:
    raw = extract_raw_token(
        authorization=request.headers.get("authorization"),
        access_token=request.query_params.get("access_token"),
    )
    if not raw:
        raise OctopError(ErrorCode.MISSING_CREDENTIALS, "missing credentials")
    return resolve_user_from_token(server, raw, method=request.method, path=request.url.path)


async def current_user(
    request: Request,
    server: OctopServer = Depends(get_server),
    authorization: str | None = Header(None),
    access_token: str | None = Query(None),
) -> User:
    cached = getattr(request.state, "octop_user", None)
    if cached is not None:
        return cast("User", cached)
    raw = extract_raw_token(authorization=authorization, access_token=access_token)
    if not raw:
        raise OctopError(ErrorCode.MISSING_CREDENTIALS, "missing credentials")
    return resolve_user_from_token(server, raw, method=request.method, path=request.url.path)


def require_permission(key: str) -> Callable[..., Awaitable[User]]:
    """Dependency factory: require the module permission ``key``.

    ``super_admin`` is bypassed inside ``user_has_permission``. Unknown keys
    fail fast at construction so typos cannot silently grant access.
    """
    if key not in PERMISSIONS:
        raise RuntimeError(f"unknown permission key: {key}")

    async def _dep(user: User = Depends(current_user)) -> User:
        if not user_has_permission(user, key):
            raise OctopError(
                ErrorCode.FORBIDDEN,
                "permission required",
                details={"permission": key},
            )
        return user

    return _dep


def require_any_permission(*keys: str) -> Callable[..., Awaitable[User]]:
    """Dependency factory: require at least one of ``keys``."""
    for key in keys:
        if key not in PERMISSIONS:
            raise RuntimeError(f"unknown permission key: {key}")

    async def _dep(user: User = Depends(current_user)) -> User:
        if not any(user_has_permission(user, key) for key in keys):
            raise OctopError(
                ErrorCode.FORBIDDEN,
                "permission required",
                details={"permission": keys[0] if keys else ""},
            )
        return user

    return _dep


def allows_super_surface(user: User, permission: str | None = None) -> bool:
    """Super-admin tier, or a custom role that holds ``permission``.

    Builtin ``admin`` and ``member`` are refused even when the permission key
    is on their template. A custom ULID is not subject to that wall.
    """
    tier = tier_of(user.role)
    if tier == "super_admin" or user.is_admin:
        return True
    if tier is None and permission is not None:
        return user_has_permission(user, permission)
    return False


def allows_admin_surface(user: User, permission: str | None = None) -> bool:
    """Admin tier or above, or a custom role that holds ``permission``.

    Builtin ``member`` is refused. Custom ULID roles are not.
    """
    tier = tier_of(user.role)
    if tier in {"super_admin", "admin"} or user.is_admin:
        return True
    if tier is None and permission is not None:
        return user_has_permission(user, permission)
    return False


def assert_secret_writer(user: User, permission: str) -> None:
    """Refuse provider-secret writes from anyone below super admin."""
    if not allows_super_surface(user, permission):
        raise OctopError(ErrorCode.FORBIDDEN, "super admin required")


def require_super_admin(permission: str | None = None) -> Callable[..., Awaitable[User]]:
    """Require the super-admin tier.

    When ``permission`` is set, a custom role template that holds that key is
    allowed. Builtin admin and member are always refused.
    """
    if permission is not None and permission not in PERMISSIONS:
        raise RuntimeError(f"unknown permission key: {permission}")

    async def _dep(user: User = Depends(current_user)) -> User:
        if allows_super_surface(user, permission):
            return user
        if permission is not None and tier_of(user.role) is None:
            raise OctopError(
                ErrorCode.FORBIDDEN,
                "permission required",
                details={"permission": permission},
            )
        raise OctopError(ErrorCode.FORBIDDEN, "super admin required")

    return _dep


def require_admin(permission: str | None = None) -> Callable[..., Awaitable[User]]:
    """Require the admin tier or super admin.

    When ``permission`` is set, a custom role template that holds that key is
    allowed. Builtin member is refused.
    """
    if permission is not None and permission not in PERMISSIONS:
        raise RuntimeError(f"unknown permission key: {permission}")

    async def _dep(user: User = Depends(current_user)) -> User:
        if allows_admin_surface(user, permission):
            return user
        if permission is not None and tier_of(user.role) is None:
            raise OctopError(
                ErrorCode.FORBIDDEN,
                "permission required",
                details={"permission": permission},
            )
        raise OctopError(ErrorCode.FORBIDDEN, "admin required")

    return _dep
