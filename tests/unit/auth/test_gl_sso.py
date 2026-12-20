"""Global League ticket SSO: verify parsing, state, replay, mapping, config, log redaction."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from octop.config import GlSsoConfig, OctopConfig, load_gl_sso_config
from octop.infra.auth.sso.gl import (
    GL_KIND,
    GlIdentity,
    GlSsoError,
    GlSsoService,
    parse_verify_response,
)
from octop.infra.db.migrate import run_migrations
from octop.infra.db.pool import SqlitePool
from octop.infra.db.services import build_shared_services
from octop.infra.users.manager import UserManager
from octop.infra.utils.log_redact import CallbackQueryRedactFilter, install_access_log_redaction
from octop.infra.utils.paths import PathLayout

REAL = GlSsoConfig(
    app_id="demo-app",
    app_secret="s3cret",
    authorize_url="https://gl.example/sso/authorize",
    verify_url="https://api.gl.example/api/v1/sso/verify",
)


def make_service(tmp_path, config: GlSsoConfig = REAL) -> GlSsoService:
    paths = PathLayout(tmp_path / ".octop")
    paths.ensure_root()
    db = SqlitePool(paths.db)
    run_migrations(db)
    services = build_shared_services(db=db, paths=paths, config=OctopConfig())
    services.user_repo.create(username="admin", role="admin")
    return GlSsoService(services, UserManager(services), config_loader=lambda: config)


@pytest.fixture
def service(tmp_path) -> GlSsoService:
    return make_service(tmp_path)


def gl_transport(handler: Callable[[httpx.Request], httpx.Response]):
    real_client = httpx.Client

    def factory(*args: object, **kwargs: object) -> httpx.Client:
        return real_client(*args, transport=httpx.MockTransport(handler), **kwargs)  # type: ignore[arg-type]

    return patch("octop.infra.auth.sso.gl.httpx.Client", side_effect=factory)


def ok(user_id: str = "100001", name: str = "张三") -> httpx.Response:
    return httpx.Response(
        200, json={"code": 0, "message": "success", "data": {"user_id": user_id, "name": name}}
    )


def started_state(service: GlSsoService) -> str:
    return service.start(redirect_after="/chat", public_base="https://octop.example").state


# --- parse_verify_response ---------------------------------------------------


def test_parse_success_keeps_user_id_as_string() -> None:
    identity = parse_verify_response(
        200, {"code": 0, "data": {"user_id": "000123", "name": " 张三 ", "roles": []}}
    )
    assert identity == GlIdentity(user_id="000123", name="张三")


@pytest.mark.parametrize(
    ("status", "body", "code"),
    [
        (400, {"code": 400, "message": "bad", "data": None}, "bad_request"),
        (401, {"code": 401, "data": None}, "credentials"),
        (403, {"code": 403, "data": None}, "forbidden"),
        (410, {"code": 410, "message": "invalid_ticket", "data": None}, "ticket_invalid"),
        (502, None, "unavailable"),
        (503, {"code": 503}, "unavailable"),
        (200, None, "verify_failed"),
        (200, {"code": "0", "data": {"user_id": "1", "name": "a"}}, "verify_failed"),
        (200, {"code": False, "data": {"user_id": "1", "name": "a"}}, "verify_failed"),
        (200, {"code": 410, "data": None}, "ticket_invalid"),
        (200, {"code": 0, "data": None}, "verify_failed"),
        (200, {"code": 0, "data": {"name": "a"}}, "verify_failed"),
        (200, {"code": 0, "data": {"user_id": 100001, "name": "a"}}, "verify_failed"),
        (200, {"code": 0, "data": {"user_id": "  ", "name": "a"}}, "verify_failed"),
        (200, {"code": 0, "data": {"user_id": "1"}}, "verify_failed"),
        (200, {"code": 0, "data": {"user_id": "1", "name": ""}}, "verify_failed"),
        (302, {"code": 0, "data": {"user_id": "1", "name": "a"}}, "verify_failed"),
    ],
)
def test_parse_rejections(status: int, body: object, code: str) -> None:
    with pytest.raises(GlSsoError) as exc:
        parse_verify_response(status, body)
    assert exc.value.code == code


# --- start / configuration ---------------------------------------------------


def test_start_builds_authorize_url_and_state(service: GlSsoService) -> None:
    started = service.start(redirect_after="/experts", public_base="https://octop.example")
    parts = urlsplit(started.url)
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == REAL.authorize_url
    assert parse_qs(parts.query) == {"app_id": ["demo-app"], "state": [started.state]}
    assert len(started.state) >= 43
    row = service._services.sso_repo.get_by_kind(GL_KIND)
    assert row is not None and row.client_secret_enc is None


def test_start_sanitizes_redirect(service: GlSsoService) -> None:
    started = service.start(redirect_after="//evil.example", public_base="https://o.example")
    claimed = service._services.sso_repo.take_login_state(started.state)
    assert claimed is not None and claimed.redirect_after == "/chat"


@pytest.mark.parametrize(
    "config",
    [
        GlSsoConfig(),
        GlSsoConfig(app_id="a", authorize_url="https://x", verify_url="https://y"),
        GlSsoConfig(app_id="a", app_secret="s", verify_url="https://y"),
    ],
)
def test_start_not_configured(tmp_path, config: GlSsoConfig) -> None:
    service = make_service(tmp_path, config)
    assert service.status()["enabled"] is False
    with pytest.raises(GlSsoError) as exc:
        service.start(redirect_after=None, public_base="https://o.example")
    assert exc.value.code == "not_configured"


def test_status_disabled_without_users(tmp_path) -> None:
    service = make_service(tmp_path)
    with patch.object(service._user_manager, "count", return_value=0):
        assert service.status() == {"enabled": False, "mock": False}


def test_load_config_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GL_SSO_APP_ID", "GL_SSO_APP_SECRET", "GL_SSO_MOCK_ENABLED"):
        monkeypatch.delenv(name, raising=False)
    assert load_gl_sso_config().mock_enabled is False
    assert load_gl_sso_config().is_configured is False
    monkeypatch.setenv("GL_SSO_APP_ID", " demo ")
    monkeypatch.setenv("GL_SSO_APP_SECRET", "secret-value")
    monkeypatch.setenv("GL_SSO_AUTHORIZE_URL", "https://gl.example/sso/authorize")
    monkeypatch.setenv("GL_SSO_VERIFY_URL", "https://api.gl.example/api/v1/sso/verify")
    monkeypatch.setenv("GL_SSO_BASE_URL", "https://octop.example/")
    cfg = load_gl_sso_config()
    assert cfg.is_configured and cfg.app_id == "demo" and cfg.base_url == "https://octop.example"
    assert "secret-value" not in repr(cfg)
    monkeypatch.setenv("GL_SSO_MOCK_ENABLED", "true")
    assert load_gl_sso_config().mock_enabled is True


# --- complete: state, ticket, verify ------------------------------------------


async def test_complete_success_sends_bearer_and_maps_user(service: GlSsoService) -> None:
    state = started_state(service)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return ok()

    with gl_transport(handler):
        done = await service.complete(ticket="T-1", state=state)

    assert len(seen) == 1
    request = seen[0]
    assert str(request.url) == REAL.verify_url
    assert request.headers["authorization"] == "Bearer s3cret"
    assert json.loads(request.content) == {"ticket": "T-1", "state": state}
    assert done.redirect_after == "/chat"

    user = service.exchange_session(done.login_code)
    assert user.username == "gl_100001"
    assert user.display_name == "张三"
    assert not user.is_admin_tier


async def test_state_unknown_or_expired_is_rejected(service: GlSsoService) -> None:
    with pytest.raises(GlSsoError) as exc:
        await service.complete(ticket="T", state="never-issued")
    assert exc.value.code == "state"

    started_state(service)
    provider = service._services.sso_repo.get_by_kind(GL_KIND)
    assert provider is not None
    service._services.sso_repo.create_login_state(
        state="old",
        provider_id=provider.id,
        nonce="",
        code_verifier="",
        redirect_after="/chat",
        expires_at=int(time.time()) - 1,
    )
    with pytest.raises(GlSsoError) as exc:
        await service.complete(ticket="T", state="old")
    assert exc.value.code == "state"


async def test_state_of_other_provider_is_rejected(service: GlSsoService) -> None:
    oidc = service._services.sso_repo.upsert_provider(
        enabled=True,
        display_name="OIDC",
        issuer="https://issuer.example/",
        client_id="c",
        client_secret_enc=None,
        scopes="openid",
        dashboard_origin=None,
    )
    service._services.sso_repo.create_login_state(
        state="oidc-state",
        provider_id=oidc.id,
        nonce="n",
        code_verifier="v",
        redirect_after="/chat",
        expires_at=int(time.time()) + 60,
    )
    with pytest.raises(GlSsoError) as exc:
        await service.complete(ticket="T", state="oidc-state")
    assert exc.value.code == "state"


async def test_replay_same_state_is_rejected_without_second_verify(
    service: GlSsoService,
) -> None:
    state = started_state(service)
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return ok()

    with gl_transport(handler):
        await service.complete(ticket="T-1", state=state)
        with pytest.raises(GlSsoError) as exc:
            await service.complete(ticket="T-1", state=state)
    assert exc.value.code == "state"
    assert len(calls) == 1


async def test_failed_verify_burns_state(service: GlSsoService) -> None:
    state = started_state(service)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(410, json={"code": 410, "message": "invalid_ticket", "data": None})

    with gl_transport(handler):
        with pytest.raises(GlSsoError) as exc:
            await service.complete(ticket="used", state=state)
        assert exc.value.code == "ticket_invalid"
        with pytest.raises(GlSsoError) as exc:
            await service.complete(ticket="used", state=state)
        assert exc.value.code == "state"
    assert service._services.user_repo.get_by_username("gl_100001") is None


async def test_missing_ticket(service: GlSsoService) -> None:
    state = started_state(service)
    with pytest.raises(GlSsoError) as exc:
        await service.complete(ticket=None, state=state)
    assert exc.value.code == "bad_request"


async def test_timeout_is_unavailable_and_not_retried(service: GlSsoService) -> None:
    state = started_state(service)
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        raise httpx.ReadTimeout("slow", request=request)

    with gl_transport(handler), pytest.raises(GlSsoError) as exc:
        await service.complete(ticket="T", state=state)
    assert exc.value.code == "unavailable"
    assert len(calls) == 1


async def test_session_code_is_single_use(service: GlSsoService) -> None:
    state = started_state(service)
    with gl_transport(lambda request: ok()):
        done = await service.complete(ticket="T", state=state)
    service.exchange_session(done.login_code)
    with pytest.raises(ValueError):
        service.exchange_session(done.login_code)


# --- account mapping ---------------------------------------------------------


async def login_as(service: GlSsoService, user_id: str, name: str):
    state = started_state(service)
    with gl_transport(lambda request: ok(user_id, name)):
        done = await service.complete(ticket=f"T-{user_id}-{name}", state=state)
    return service.exchange_session(done.login_code)


async def test_same_user_id_reuses_account_and_refreshes_name(service: GlSsoService) -> None:
    first = await login_as(service, "100001", "张三")
    second = await login_as(service, "100001", "张三丰")
    assert second.id == first.id
    assert second.display_name == "张三丰"
    row = service._services.user_repo.get(first.id)
    assert row is not None and row.display_name == "张三丰"


async def test_same_name_different_user_id_creates_two_accounts(service: GlSsoService) -> None:
    a = await login_as(service, "100001", "张三")
    b = await login_as(service, "100002", "张三")
    assert a.id != b.id
    assert {a.username, b.username} == {"gl_100001", "gl_100002"}


async def test_no_merge_with_existing_local_account(service: GlSsoService) -> None:
    local_id = service._services.user_repo.create(username="zhangsan", role="member")
    user = await login_as(service, "100001", "zhangsan")
    assert user.id != local_id


async def test_disabled_local_account_is_rejected(service: GlSsoService) -> None:
    user = await login_as(service, "100001", "张三")
    await service._user_manager.disable(user.username)
    state = started_state(service)
    with gl_transport(lambda request: ok()), pytest.raises(GlSsoError) as exc:
        await service.complete(ticket="T-again", state=state)
    assert exc.value.code == "disabled"


# --- mock branch -------------------------------------------------------------


async def test_mock_branch_never_calls_network(tmp_path) -> None:
    service = make_service(tmp_path, GlSsoConfig(mock_enabled=True))
    assert service.status() == {"enabled": True, "mock": True}
    started = service.start(redirect_after="/chat", public_base="http://127.0.0.1:8088")
    parts = urlsplit(started.url)
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == "http://127.0.0.1:8088/sso/callback"
    query = parse_qs(parts.query)
    assert query["state"] == [started.state]

    def forbidden(request: httpx.Request) -> httpx.Response:
        raise AssertionError("mock mode must not call GL")

    with gl_transport(forbidden):
        done = await service.complete(ticket=query["ticket"][0], state=started.state)
    assert service.exchange_session(done.login_code).username == "gl_mock-100001"


async def test_mock_rejects_foreign_ticket(tmp_path) -> None:
    service = make_service(tmp_path, GlSsoConfig(mock_enabled=True))
    state = started_state(service)
    with pytest.raises(GlSsoError) as exc:
        await service.complete(ticket="real-ticket", state=state)
    assert exc.value.code == "ticket_invalid"


# --- access log redaction ----------------------------------------------------


def access_record(path: str) -> logging.LogRecord:
    return logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        1,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:5000", "GET", path, "1.1", 302),
        None,
    )


def test_callback_query_is_redacted() -> None:
    record = access_record("/sso/callback?ticket=TKT-secret&state=STATE-secret")
    assert CallbackQueryRedactFilter().filter(record) is True
    message = record.getMessage()
    assert "TKT-secret" not in message and "STATE-secret" not in message
    assert "/sso/callback?[redacted]" in message


@pytest.mark.parametrize("path", ["/api/chat?x=1", "/sso/callback", "/sso/start?redirect=/chat"])
def test_other_paths_are_untouched(path: str) -> None:
    record = access_record(path)
    CallbackQueryRedactFilter().filter(record)
    assert path in record.getMessage()


def test_install_is_idempotent_and_survives_uvicorn_config() -> None:
    import uvicorn

    access = logging.getLogger("uvicorn.access")
    before = list(access.filters)
    try:
        install_access_log_redaction()
        install_access_log_redaction()
        uvicorn.Config(app=lambda *a: None, log_level="info")
        filters = [f for f in access.filters if isinstance(f, CallbackQueryRedactFilter)]
        assert len(filters) == 1
    finally:
        access.filters[:] = before
