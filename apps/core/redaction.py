"""structlog processor that masks credentials before a log line is rendered."""

from collections.abc import Mapping, MutableMapping
from typing import Any

REDACTED = "****"

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "password_confirm",
        "new_password",
        "old_password",
        "token",
        "refresh",
        "access",
        "otp",
        "code",
        "secret",
        "authorization",
        "cookie",
        "api_key",
    }
)


def redact(value: Any) -> Any:
    """Return a copy of ``value`` with sensitive keys masked, recursing through dicts and lists."""
    if isinstance(value, Mapping):
        return {key: REDACTED if str(key).lower() in SENSITIVE_KEYS else redact(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [redact(item) for item in value]
    return value


def redact_sensitive(_logger: Any, _method: str, event_dict: MutableMapping[str, Any]) -> MutableMapping[str, Any]:
    """structlog processor: ``event_dict`` keys and nested payloads are masked, the event text is left alone."""
    for key in list(event_dict):
        if key == "event":
            continue
        event_dict[key] = REDACTED if key.lower() in SENSITIVE_KEYS else redact(event_dict[key])
    return event_dict
