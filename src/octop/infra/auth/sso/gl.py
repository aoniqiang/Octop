"""Global League ticket SSO: one-time ticket + server-to-server verify.

Protocol (GL v0.1): the browser goes to ``GL_SSO_AUTHORIZE_URL?app_id&state``;
GL redirects back to ``/sso/callback?ticket&state`` with a 60-second ticket
bound to that state; Octop then calls ``POST GL_SSO_VERIFY_URL`` with
``Authorization: Bearer <app_secret>`` and ``{"ticket", "state"}``.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import Any
from urllib.parse import urlencode

import httpx

from octop.config import GlSsoConfig, load_gl_sso_config
from octop.infra.auth.sso.redirect_after import sanitize_redirect_after
from octop.infra.db.repos.sso import SsoProviderRow
from octop.infra.db.services import SharedServices
from octop.infra.errors import ErrorCode, OctopError
from octop.infra.users.identity import User
from octop.infra.users.manager import UserManager

GL_KIND = "gl"
GL_CALLBACK_PATH = "/sso/callback"
GL_COMPLETE_PATH = "/login/sso/complete"
MOCK_TICKET_PREFIX = "mock-"

_STATE_TTL_SECONDS = 300
_LOGIN_CODE_TTL_SECONDS = 60
_HTTP_TIMEOUT = httpx.Timeout(10.0, connect=5.0)
_DISPLAY_NAME = "Global League"

# GL documents the same value in the HTTP status and the JSON ``code``.
_STATUS_ERRORS = {
    400: "bad_request",
    401: "credentials",
    403: "forbidden",
    410: "ticket_invalid",
}

logger = logging.getLogger(__name__)


class GlSsoError(Exception):
    """A GL login step failed; ``code`` is the ``sso_error`` sent to the login page."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class GlIdentity:
    user_id: str
    name: str


@dataclass(frozen=True)
class GlStart:
    url: str
    state: str


@dataclass(frozen=True)
class GlCompletion:
    login_code: str
    redirect_after: str


_MOCK_IDENTITY = GlIdentity(user_id="mock-100001", name="GL Mock")


def parse_verify_response(status: int, body: object) -> GlIdentity:
    """Accept only HTTP 200 + numeric ``code == 0`` + non-empty ``user_id`` and ``name``."""
    if status in _STATUS_ERRORS:
        raise GlSsoError(_STATUS_ERRORS[status])
    if status >= 500:
        raise GlSsoError("unavailable")
    if status != 200 or not isinstance(body, dict):
        raise GlSsoError("verify_failed")
    code = body.get("code")
    if type(code) is not int:
        raise GlSsoError("verify_failed")
    if code != 0:
        raise GlSsoError(_STATUS_ERRORS.get(code, "verify_failed"))
    data = body.get("data")
    if not isinstance(data, dict):
        raise GlSsoError("verify_failed")
    user_id = data.get("user_id")
    name = data.get("name")
    if not isinstance(user_id, str) or not user_id.strip():
        raise GlSsoError("verify_failed")
    if not isinstance(name, str) or not name.strip():
        raise GlSsoError("verify_failed")
    return GlIdentity(user_id=user_id, name=name.strip())


class GlSsoService:
    """Coordinates the GL login state, ticket verification, and local account mapping."""

    def __init__(
        self,
        services: SharedServices,
        user_manager: UserManager,
        config_loader: Callable[[], GlSsoConfig] = load_gl_sso_config,
    ) -> None:
        self._services = services
        self._user_manager = user_manager
        self._load_config = config_loader

    def config(self) -> GlSsoConfig:
        return self._load_config()

    def status(self) -> dict[str, bool]:
        cfg = self.config()
        return {
            "enabled": cfg.is_configured and self._user_manager.count() > 0,
            "mock": cfg.mock_enabled,
        }

    def frontend_base(self, public_base: str) -> str:
        return (self.config().base_url or public_base).rstrip("/")

    def callback_url(self, public_base: str) -> str:
        cfg = self.config()
        if cfg.callback_url:
            return cfg.callback_url
        return f"{self.frontend_base(public_base)}{GL_CALLBACK_PATH}"

    def start(self, *, redirect_after: str | None, public_base: str) -> GlStart:
        cfg = self.config()
        if not cfg.is_configured or self._user_manager.count() == 0:
            raise GlSsoError("not_configured")
        self._services.sso_repo.delete_expired()
        provider = self._provider_row(cfg)
        state = secrets.token_urlsafe(32)
        self._services.sso_repo.create_login_state(
            state=state,
            provider_id=provider.id,
            nonce="",
            code_verifier="",
            redirect_after=sanitize_redirect_after(redirect_after),
            expires_at=int(time.time()) + _STATE_TTL_SECONDS,
        )
        if cfg.mock_enabled:
            ticket = MOCK_TICKET_PREFIX + secrets.token_urlsafe(16)
            query = urlencode({"ticket": ticket, "state": state})
            return GlStart(url=f"{self.callback_url(public_base)}?{query}", state=state)
        separator = "&" if "?" in cfg.authorize_url else "?"
        query = urlencode({"app_id": cfg.app_id, "state": state})
        return GlStart(url=f"{cfg.authorize_url}{separator}{query}", state=state)

    async def complete(self, *, ticket: str | None, state: str) -> GlCompletion:
        """Claim ``state`` once, verify ``ticket`` with GL, and attach a login code."""
        self._services.sso_repo.delete_expired()
        login_state = self._services.sso_repo.take_login_state(state)
        if login_state is None:
            raise GlSsoError("state")
        provider = self._services.sso_repo.get_by_id(login_state.provider_id)
        if provider is None or provider.kind != GL_KIND:
            raise GlSsoError("state")
        cfg = self.config()
        if not cfg.is_configured:
            raise GlSsoError("not_configured")
        if not ticket:
            raise GlSsoError("bad_request")

        identity = await asyncio.get_running_loop().run_in_executor(
            None, partial(self.verify, cfg, ticket=ticket, state=state)
        )
        try:
            user = await self._user_manager.resolve_or_create_sso_user(
                provider_id=provider.id,
                subject=identity.user_id,
                claims={"preferred_username": f"gl_{identity.user_id}", "name": identity.name},
                refresh_display_name=True,
            )
        except OctopError as exc:
            if exc.code is ErrorCode.USER_DISABLED:
                raise GlSsoError("disabled") from exc
            raise GlSsoError("generic") from exc

        login_code = secrets.token_urlsafe(32)
        self._services.sso_repo.attach_login_code(
            state,
            login_code=login_code,
            user_id=user.id,
            expires_at=int(time.time()) + _LOGIN_CODE_TTL_SECONDS,
        )
        return GlCompletion(login_code=login_code, redirect_after=login_state.redirect_after)

    def verify(self, cfg: GlSsoConfig, *, ticket: str, state: str) -> GlIdentity:
        """Call GL once. Timeouts are not retried: a ticket can only succeed once."""
        if cfg.mock_enabled:
            if not ticket.startswith(MOCK_TICKET_PREFIX):
                raise GlSsoError("ticket_invalid")
            return _MOCK_IDENTITY
        try:
            with httpx.Client(timeout=_HTTP_TIMEOUT) as client:
                response = client.post(
                    cfg.verify_url,
                    headers={"Authorization": f"Bearer {cfg.app_secret}"},
                    json={"ticket": ticket, "state": state},
                )
        except httpx.HTTPError as exc:
            logger.warning("GL SSO verify request failed: %s", type(exc).__name__)
            raise GlSsoError("unavailable") from exc
        body: Any
        try:
            body = response.json()
        except ValueError:
            body = None
        try:
            return parse_verify_response(response.status_code, body)
        except GlSsoError as exc:
            logger.warning(
                "GL SSO verify rejected: http=%s sso_error=%s", response.status_code, exc.code
            )
            raise

    def exchange_session(self, login_code: str) -> User:
        consumed = self._services.sso_repo.consume_login_code(login_code)
        if consumed is None:
            raise ValueError("invalid or expired SSO login code")
        user = self._user_manager.get_by_id(consumed["user_id"])
        if user is None:
            raise ValueError("SSO user is unavailable")
        self._services.user_repo.touch_last_login(user.id)
        self._services.audit_repo.write(
            actor=user.username, action="auth.gl_sso_login", target=user.username
        )
        return user

    def _provider_row(self, cfg: GlSsoConfig) -> SsoProviderRow:
        """Keep one ``sso_providers`` row for identity links; the secret stays in env."""
        row = self._services.sso_repo.get_by_kind(GL_KIND)
        if row is not None and row.enabled and row.client_id == cfg.app_id:
            return row
        return self._services.sso_repo.upsert_by_kind(
            GL_KIND,
            enabled=True,
            display_name=_DISPLAY_NAME,
            issuer="",
            client_id=cfg.app_id,
            client_secret_enc=None,
            scopes="",
            dashboard_origin=None,
            extra={},
        )
