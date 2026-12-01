"""Inject Octop ``configurable.user`` into upstream OpenAI ``user`` field.

LiteLLM (and OpenAI-compatible proxies) attribute spend / end-user RPM to the
request body ``user``. Harness already places ``ChatRequest.user`` into
``configurable["user"]``; this middleware copies it into
``ModelRequest.model_settings`` so langchain's ``bind_tools(..., **model_settings)``
sends it on every model call without patching octop-harness.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langgraph.config import get_config


def _user_id_str() -> str | None:
    try:
        configurable = dict(get_config().get("configurable") or {})
    except RuntimeError:
        return None
    raw = configurable.get("user")
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return str(raw) if raw > 0 else None
    text = str(raw).strip()
    return text or None


def _with_upstream_user(request: ModelRequest[Any]) -> ModelRequest[Any]:
    user_id = _user_id_str()
    if user_id is None:
        return request
    settings = dict(getattr(request, "model_settings", None) or {})
    if settings.get("user") == user_id:
        return request
    settings["user"] = user_id
    return request.override(model_settings=settings)


class UpstreamUserMiddleware(AgentMiddleware[Any, Any]):
    """Pass Octop user id to LiteLLM / OpenAI as body ``user``."""

    def wrap_model_call(
        self,
        request: ModelRequest[Any],
        handler: Callable[[ModelRequest[Any]], ModelResponse[Any]],
    ) -> ModelResponse[Any]:
        return handler(_with_upstream_user(request))

    async def awrap_model_call(
        self,
        request: ModelRequest[Any],
        handler: Callable[[ModelRequest[Any]], Awaitable[ModelResponse[Any]]],
    ) -> ModelResponse[Any]:
        return await handler(_with_upstream_user(request))


__all__ = ["UpstreamUserMiddleware"]
