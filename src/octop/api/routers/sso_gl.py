"""Global League ticket SSO routes (``/sso/*``, outside the ``/api`` JWT gate)."""

from __future__ import annotations

import asyncio
import secrets
from functools import partial
from typing import Any, cast
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from octop.api.common.public_base import resolve_public_base
from octop.api.common.sso_cookie import (
    GL_SESSION_COOKIE,
    GL_SESSION_TTL_SECONDS,
    GL_STATE_COOKIE,
    GL_STATE_TTL_SECONDS,
    delete_gl_cookie,
    set_gl_cookie,
)
from octop.api.deps import get_server
from octop.api.routers.auth_oidc import login_token_response
from octop.infra.auth.sso.gl import GL_COMPLETE_PATH, GlSsoError, GlSsoService
from octop.infra.errors import ErrorCode, OctopError
from octop.infra.utils.locale import resolve_request_locale

router = APIRouter()

_NO_STORE_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


class GlSsoStatus(BaseModel):
    enabled: bool = Field(description="Whether the GL login button should be shown.")
    mock: bool = Field(description="Local mock mode (GL_SSO_MOCK_ENABLED); never in production.")


def _service(server: Any) -> GlSsoService:
    return cast(GlSsoService, server.gl_sso_service)


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=302, headers=_NO_STORE_HEADERS)


def _error_redirect(service: GlSsoService, request: Request, code: str) -> RedirectResponse:
    frontend = service.frontend_base(resolve_public_base(request))
    return _redirect(f"{frontend}/login?{urlencode({'sso_error': code})}")


def _states_match(stored: str | None, state: str | None) -> bool:
    if not stored or not state:
        return False
    return secrets.compare_digest(stored.encode(), state.encode())


@router.get("/sso/status", summary="GL SSO login button status", response_model=GlSsoStatus)
async def gl_sso_status(server: Any = Depends(get_server)) -> GlSsoStatus:
    """Return whether Global League login is configured (no secrets are exposed)."""
    return GlSsoStatus(**_service(server).status())


@router.get("/sso/start", summary="Begin GL SSO login")
async def gl_sso_start(
    request: Request,
    redirect: str | None = None,
    server: Any = Depends(get_server),
) -> RedirectResponse:
    """Create a one-time state, set it as an HttpOnly cookie, and redirect to GL."""
    service = _service(server)
    try:
        started = await asyncio.get_running_loop().run_in_executor(
            None,
            partial(
                service.start,
                redirect_after=redirect,
                public_base=resolve_public_base(request),
            ),
        )
    except GlSsoError as exc:
        return _error_redirect(service, request, exc.code)
    response = _redirect(started.url)
    set_gl_cookie(response, request, GL_STATE_COOKIE, started.state, GL_STATE_TTL_SECONDS)
    return response


@router.get("/sso/callback", summary="GL SSO callback")
async def gl_sso_callback(
    request: Request,
    ticket: str | None = None,
    state: str | None = None,
    server: Any = Depends(get_server),
) -> RedirectResponse:
    """Check the state cookie, verify the ticket with GL, and hand off a session cookie."""
    service = _service(server)
    if not _states_match(request.cookies.get(GL_STATE_COOKIE), state):
        response = _error_redirect(service, request, "state")
    else:
        assert state is not None
        try:
            done = await service.complete(ticket=ticket, state=state)
        except GlSsoError as exc:
            response = _error_redirect(service, request, exc.code)
        else:
            frontend = service.frontend_base(resolve_public_base(request))
            query = urlencode({"redirect": done.redirect_after})
            response = _redirect(f"{frontend}{GL_COMPLETE_PATH}?{query}")
            set_gl_cookie(
                response, request, GL_SESSION_COOKIE, done.login_code, GL_SESSION_TTL_SECONDS
            )
    delete_gl_cookie(response, request, GL_STATE_COOKIE)
    return response


@router.post("/sso/session", summary="Exchange the GL handoff cookie for a session")
async def gl_sso_session(request: Request, server: Any = Depends(get_server)) -> JSONResponse:
    """Consume the one-time HttpOnly handoff cookie and return the standard JWT login body."""
    code = request.cookies.get(GL_SESSION_COOKIE)
    try:
        if not code:
            raise ValueError("missing GL SSO session cookie")
        user = await asyncio.get_running_loop().run_in_executor(
            None, partial(_service(server).exchange_session, code)
        )
    except ValueError as exc:
        err = OctopError.localized(ErrorCode.OIDC_BAD_REQUEST, detail=str(exc))
        response = JSONResponse(
            status_code=err.status,
            content=err.to_envelope(locale=resolve_request_locale(request)),
            headers=_NO_STORE_HEADERS,
        )
    else:
        response = JSONResponse(login_token_response(user, server), headers=_NO_STORE_HEADERS)
    delete_gl_cookie(response, request, GL_SESSION_COOKIE)
    return response
