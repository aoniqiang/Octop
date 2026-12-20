"""Global League ticket SSO HTTP routes (/sso/*)."""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from octop.config import GlSsoConfig
from tests.support.auth import bearer, bootstrap_admin

_GL_ENV = (
    "GL_SSO_APP_ID",
    "GL_SSO_APP_SECRET",
    "GL_SSO_AUTHORIZE_URL",
    "GL_SSO_VERIFY_URL",
    "GL_SSO_BASE_URL",
    "GL_SSO_CALLBACK_URL",
    "GL_SSO_MOCK_ENABLED",
)


@pytest.fixture
async def client(app_client, monkeypatch: pytest.MonkeyPatch):
    for name in _GL_ENV:
        monkeypatch.delenv(name, raising=False)
    c, srv, home = app_client
    await bootstrap_admin(c, home)
    c.cookies.clear()
    yield c, srv


def assert_no_store(response: httpx.Response) -> None:
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["referrer-policy"] == "no-referrer"


def sso_error(response: httpx.Response) -> str | None:
    location = urlsplit(response.headers["location"])
    assert location.path == "/login"
    return parse_qs(location.query).get("sso_error", [None])[0]


async def test_not_configured_redirects_with_error(client) -> None:
    c, _srv = client
    status = await c.get("/sso/status")
    assert status.status_code == 200
    assert status.json() == {"enabled": False, "mock": False}

    response = await c.get("/sso/start")
    assert response.status_code == 302
    assert sso_error(response) == "not_configured"
    assert_no_store(response)
    assert "octop_gl_state" not in response.cookies


async def test_start_sets_state_cookie_and_redirects_to_gl(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    c, _srv = client
    monkeypatch.setenv("GL_SSO_APP_ID", "demo-app")
    monkeypatch.setenv("GL_SSO_APP_SECRET", "s3cret")
    monkeypatch.setenv("GL_SSO_AUTHORIZE_URL", "https://gl.example/sso/authorize")
    monkeypatch.setenv("GL_SSO_VERIFY_URL", "https://api.gl.example/api/v1/sso/verify")

    assert (await c.get("/sso/status")).json() == {"enabled": True, "mock": False}
    response = await c.get("/sso/start", params={"redirect": "/experts"})
    assert response.status_code == 302
    assert_no_store(response)
    location = urlsplit(response.headers["location"])
    assert location.netloc == "gl.example"
    query = parse_qs(location.query)
    assert query["app_id"] == ["demo-app"]
    state = query["state"][0]
    assert response.cookies["octop_gl_state"] == state
    cookie_header = response.headers["set-cookie"].lower()
    assert "httponly" in cookie_header
    assert "path=/sso" in cookie_header
    assert "samesite=lax" in cookie_header
    assert "s3cret" not in response.headers["location"]


async def test_callback_state_mismatch_or_missing_cookie(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    c, _srv = client
    monkeypatch.setenv("GL_SSO_MOCK_ENABLED", "true")
    start = await c.get("/sso/start")
    state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]

    wrong = await c.get("/sso/callback", params={"ticket": "mock-x", "state": "other"})
    assert wrong.status_code == 302
    assert sso_error(wrong) == "state"
    assert_no_store(wrong)

    c.cookies.clear()
    no_cookie = await c.get("/sso/callback", params={"ticket": "mock-x", "state": state})
    assert sso_error(no_cookie) == "state"


async def test_mock_round_trip_and_session_is_single_use(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    c, _srv = client
    monkeypatch.setenv("GL_SSO_MOCK_ENABLED", "true")
    assert (await c.get("/sso/status")).json() == {"enabled": True, "mock": True}

    start = await c.get("/sso/start", params={"redirect": "/tasks"})
    callback_url = urlsplit(start.headers["location"])
    assert callback_url.path == "/sso/callback"
    query = parse_qs(callback_url.query)

    callback = await c.get(
        "/sso/callback", params={"ticket": query["ticket"][0], "state": query["state"][0]}
    )
    assert callback.status_code == 302
    assert_no_store(callback)
    landing = urlsplit(callback.headers["location"])
    assert landing.path == "/login/sso/complete"
    assert parse_qs(landing.query) == {"redirect": ["/tasks"]}
    assert "ticket" not in callback.headers["location"]
    assert "state" not in landing.query
    assert "octop_gl_session" in callback.cookies

    session = await c.post("/sso/session")
    assert session.status_code == 200
    assert_no_store(session)
    body = session.json()
    assert body["token_type"] == "Bearer"
    assert body["user"]["username"] == "gl_mock-100001"
    assert body["user"]["display_name"] == "GL Mock"

    me = await c.get("/api/auth/me", headers=bearer(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["username"] == "gl_mock-100001"

    again = await c.post("/sso/session")
    assert again.status_code == 400

    replay = await c.get(
        "/sso/callback", params={"ticket": query["ticket"][0], "state": query["state"][0]}
    )
    assert sso_error(replay) == "state"


async def test_verify_failure_redirects_without_session(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    c, srv = client
    monkeypatch.setenv("GL_SSO_MOCK_ENABLED", "true")
    start = await c.get("/sso/start")
    state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]

    callback = await c.get("/sso/callback", params={"ticket": "forged", "state": state})
    assert sso_error(callback) == "ticket_invalid"
    assert "octop_gl_session" not in callback.cookies
    assert (await c.post("/sso/session")).status_code == 400
    assert srv.services.user_repo.get_by_username("gl_mock-100001") is None


async def test_configured_verify_maps_gl_errors(client, monkeypatch: pytest.MonkeyPatch) -> None:
    c, srv = client
    config = GlSsoConfig(
        app_id="demo-app",
        app_secret="s3cret",
        authorize_url="https://gl.example/sso/authorize",
        verify_url="https://api.gl.example/api/v1/sso/verify",
    )
    service = srv.gl_sso_service
    monkeypatch.setattr(service, "_load_config", lambda: config)

    def forbidden(_cfg, *, ticket: str, state: str):
        from octop.infra.auth.sso.gl import GlSsoError

        raise GlSsoError("forbidden")

    monkeypatch.setattr(service, "verify", forbidden)
    start = await c.get("/sso/start")
    state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
    callback = await c.get("/sso/callback", params={"ticket": "T", "state": state})
    assert sso_error(callback) == "forbidden"
