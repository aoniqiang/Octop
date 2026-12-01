"""UpstreamUserMiddleware copies configurable.user into model_settings.user."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import pytest
from langchain.agents.middleware import ModelRequest
from langchain_core.messages import HumanMessage

from octop.infra.agents.middleware import upstream_user


def _request(**model_settings: Any) -> ModelRequest[Any]:
    return ModelRequest(
        model=object(),  # type: ignore[arg-type]
        messages=[HumanMessage(content="hi")],
        system_message=None,
        tools=[],
        tool_choice=None,
        response_format=None,
        state={},  # type: ignore[arg-type]
        runtime=None,  # type: ignore[arg-type]
        model_settings=dict(model_settings),
    )


@pytest.mark.asyncio
async def test_injects_user_into_model_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        upstream_user,
        "get_config",
        lambda: {"configurable": {"user": "42"}},
    )
    handler = AsyncMock(return_value=object())
    request = _request(temperature=0.2)

    await upstream_user.UpstreamUserMiddleware().awrap_model_call(request, handler)

    forwarded = handler.await_args.args[0]
    assert forwarded.model_settings["user"] == "42"
    assert forwarded.model_settings["temperature"] == 0.2


@pytest.mark.asyncio
async def test_skips_when_user_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(upstream_user, "get_config", lambda: {"configurable": {}})
    handler = AsyncMock(return_value=object())
    request = _request()

    await upstream_user.UpstreamUserMiddleware().awrap_model_call(request, handler)

    assert handler.await_args.args[0] is request
