"""Tier walls on high-risk routes, and legacy JWT claims."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from tests.support.app import ensure_control_plane_bound
from tests.support.auth import TEST_PASSWORD, bearer, bootstrap_admin, login

from octop.api.app import build_app
from octop.api.deps import sign_token
from octop.infra.auth.tokens import PURPOSE_ACCESS
from octop.infra.db.repos.user_roles import UserRoleRepo
from octop.infra.server import OctopServer
from octop.infra.users.password import hash_password


@pytest.fixture
async def client(tmp_path: Path):
    srv = OctopServer(home=tmp_path)
    await srv.start()
    await ensure_control_plane_bound(srv)
    app = build_app(srv)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as c:
        yield c, srv, tmp_path
    await srv.stop()


def _add_user(srv: OctopServer, username: str, role: str, permissions: list[str]) -> None:
    assert srv.services is not None
    srv.services.user_repo.create(
        username=username,
        password_hash=hash_password(TEST_PASSWORD),
        role=role,
        permissions=permissions,
    )


async def test_legacy_role_claim_still_opens_auth_me(client) -> None:
    c, srv, home = client
    await bootstrap_admin(c, home)
    assert srv.user_manager is not None
    assert srv.services is not None
    user = srv.user_manager.get("admin")
    assert user is not None
    assert user.role == "super_admin"
    secret = srv.services.secret_repo.get("jwt")
    assert secret is not None
    legacy = sign_token(
        secret,
        sub=user.id,
        uname=user.username,
        role="admin",
        purpose=PURPOSE_ACCESS,
        ttl_seconds=3600,
    )
    response = await c.get("/api/auth/me", headers=bearer(legacy))
    assert response.status_code == 200
    assert response.json()["role"] == "super_admin"


async def test_high_risk_route_is_super_admin_only(client) -> None:
    c, srv, home = client
    await bootstrap_admin(c, home)
    assert srv.services is not None
    _add_user(srv, "employee", "member", ["envs"])
    _add_user(srv, "lead", "admin", ["envs"])
    custom = UserRoleRepo(srv.services.db).create(
        user_role_name="值班",
        permissions=["envs"],
        policies=[],
    )
    _add_user(srv, "duty", custom.user_role_id, ["envs"])
    blocked = UserRoleRepo(srv.services.db).create(
        user_role_name="访客模板",
        permissions=["browser"],
        policies=[],
    )
    _add_user(srv, "guest", blocked.user_role_id, ["browser"])

    super_token = await login(c, username="admin")
    member_token = await login(c, username="employee")
    admin_token = await login(c, username="lead")
    custom_token = await login(c, username="duty")
    guest_token = await login(c, username="guest")

    allowed = await c.get("/api/envs", headers=bearer(super_token))
    assert allowed.status_code == 200
    for token in (member_token, admin_token, guest_token):
        denied = await c.get("/api/envs", headers=bearer(token))
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "FORBIDDEN"
    custom_ok = await c.get("/api/envs", headers=bearer(custom_token))
    assert custom_ok.status_code == 200
