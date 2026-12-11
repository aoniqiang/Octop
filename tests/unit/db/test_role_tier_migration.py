"""Builtin role migration is re-entrant and dialect-neutral."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

from octop.infra.db.migrate import _foreign_keys_to_user_role, run_migrations
from octop.infra.db.pool import SqlitePool
from octop.infra.db.repos.user_roles import (
    UserRoleRepo,
    legacy_admin_is_super,
    present_stored_role,
)
from octop.infra.db.repos.users import UserRepo


def _rewind_to_legacy_roles(db: SqlitePool, user_id: int) -> None:
    now = 1
    with db.transaction() as conn:
        conn.execute("DELETE FROM user_role")
        conn.execute(
            "INSERT INTO user_role("
            "user_role_id, user_role_name, permissions, policies, created_at, updated_at"
            ") VALUES ('admin', '管理员', '[]', '[]', ?, ?)",
            (now, now),
        )
        conn.execute(
            "INSERT INTO user_role("
            "user_role_id, user_role_name, permissions, policies, created_at, updated_at"
            ") VALUES ('user', '用户', ?, '[]', ?, ?)",
            (json.dumps(["browser"]), now, now),
        )
        conn.execute("UPDATE users SET role = 'admin' WHERE id = ?", (user_id,))
        conn.execute(
            "INSERT INTO user_invites(code, created_by, created_at, expires_at, role) "
            "VALUES ('LEGACY1', ?, ?, ?, 'user')",
            (user_id, now, now + 60),
        )


def test_legacy_roles_migrate_once_and_stay_put(tmp_path: Path) -> None:
    db = SqlitePool(tmp_path / "octop.db")
    run_migrations(db)
    users = UserRepo(db)
    uid = users.create(username="god", password_hash="x", role="member")
    _rewind_to_legacy_roles(db, uid)

    assert legacy_admin_is_super(db) is True
    assert present_stored_role(db, "admin") == "super_admin"
    assert present_stored_role(db, "user") == "member"
    custom = "01ARZ3NDEKTSV4RRFFQ69G5FAV"
    assert present_stored_role(db, custom) == custom

    run_migrations(db)
    roles = UserRoleRepo(db)
    god = users.get(uid)
    assert god is not None and god.role == "super_admin"
    with db.connect() as conn:
        invite = conn.execute(
            "SELECT role FROM user_invites WHERE code = 'LEGACY1'"
        ).fetchone()
    assert invite is not None
    assert invite["role"] == "member"
    assert roles.get("user") is None
    super_row = roles.get("super_admin")
    admin = roles.get("admin")
    member = roles.get("member")
    assert super_row is not None and super_row.is_admin
    assert super_row.user_role_name == "超级管理员"
    assert admin is not None and not admin.is_admin
    assert admin.user_role_name == "管理员"
    assert member is not None
    assert member.permissions == ["browser"]
    assert legacy_admin_is_super(db) is False
    assert present_stored_role(db, "admin") == "admin"

    run_migrations(db)
    again = users.get(uid)
    assert again is not None and again.role == "super_admin"
    listed = [row.user_role_id for row in roles.list_all()]
    assert listed.count("super_admin") == 1
    assert listed.count("admin") == 1
    assert listed.count("member") == 1
    assert "user" not in listed

    middle = users.create(username="lead", password_hash="x", role="admin")
    run_migrations(db)
    stored = users.get(middle)
    assert stored is not None and stored.role == "admin"
    db.close()


def test_role_migration_sql_is_portable() -> None:
    import octop.infra.db.migrate as migrate
    import octop.infra.db.repos.user_roles as user_roles

    role_sql = "\n".join(
        inspect.getsource(fn)
        for fn in (
            migrate._migrate_builtin_role_ids,
            migrate._rename_role_template,
            migrate._insert_role_if_missing,
            migrate._seed_user_roles,
            migrate._foreign_keys_to_user_role,
            user_roles.legacy_admin_is_super,
            user_roles.present_stored_role,
            user_roles.UserRoleRepo.list_all,
        )
    )
    assert "INSERT OR IGNORE" not in role_sql
    assert "INSERT OR REPLACE" not in role_sql
    assert "INSERT OR " not in role_sql
    fk_source = inspect.getsource(_foreign_keys_to_user_role)
    assert "information_schema" in fk_source
    assert "current_schema()" in fk_source
    assert "PRAGMA foreign_key_list" in fk_source
    # Placeholders stay `?`; the pool rewrites them for PostgreSQL.
    assert "ccu.column_name = 'user_role_id'" in fk_source
