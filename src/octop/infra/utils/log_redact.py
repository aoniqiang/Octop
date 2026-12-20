"""Keep one-time SSO credentials in callback query strings out of access logs."""

from __future__ import annotations

import logging

_REDACTED_QUERY_PATHS = frozenset({"/sso/callback"})
_ACCESS_LOGGER = "uvicorn.access"


class CallbackQueryRedactFilter(logging.Filter):
    """Rewrite ``/sso/callback?ticket=…&state=…`` to ``/sso/callback?[redacted]``.

    uvicorn's access record args are ``(client, method, path_with_query, http_version, status)``.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) >= 3 and isinstance(args[2], str):
            path, sep, _query = args[2].partition("?")
            if sep and path in _REDACTED_QUERY_PATHS:
                record.args = (*args[:2], f"{path}?[redacted]", *args[3:])
        return True


def install_access_log_redaction() -> None:
    """Attach the filter to uvicorn's access logger once (idempotent)."""
    access = logging.getLogger(_ACCESS_LOGGER)
    if not any(isinstance(item, CallbackQueryRedactFilter) for item in access.filters):
        access.addFilter(CallbackQueryRedactFilter())
