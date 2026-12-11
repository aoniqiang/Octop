"""tests/unit/test_identity.py"""

from __future__ import annotations

import pytest

from octop.infra.users.identity import Role, User


def test_role_values():
    assert Role("super_admin") is Role.SUPER_ADMIN
    assert Role("admin") is Role.ADMIN
    assert Role("member") is Role.MEMBER
    assert Role("user") is Role.USER
    with pytest.raises(ValueError):
        Role("nope")


def test_user_label_falls_back_to_username():
    u = User(id=1, username="alice", role=Role.USER, display_name=None)
    assert u.label == "alice"
    u2 = User(id=2, username="bob", role=Role.USER, display_name="Bobby")
    assert u2.label == "Bobby"


def test_user_is_admin():
    assert User(id=1, username="a", role=Role.SUPER_ADMIN, display_name=None).is_admin
    assert not User(id=2, username="b", role=Role.ADMIN, display_name=None).is_admin
    assert not User(id=3, username="c", role=Role.MEMBER, display_name=None).is_admin
    assert not User(id=4, username="d", role=Role.USER, display_name=None).is_admin
