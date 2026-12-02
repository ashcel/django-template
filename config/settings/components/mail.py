"""Django 6.1 ``MAILERS`` built from a single ``MAILER_URL``.

Schemes (django-environ): ``consolemail://``, ``filemail:///path``, ``dummymail://``,
``locmemmail://``, ``smtp://user:pass@host:25``, ``smtp+tls://...`` (STARTTLS) and
``smtps://...`` (implicit TLS). The legacy ``EMAIL_*`` settings are deliberately not used.
"""

from typing import Any

from .env import env

_SMTP = "django.core.mail.backends.smtp.EmailBackend"


def mailers_from_url(default: str) -> dict[str, dict[str, Any]]:
    parsed = env.email_url("MAILER_URL", default=default)
    backend = parsed["EMAIL_BACKEND"]
    options: dict[str, Any] = {}
    if backend == _SMTP:
        options = {
            "host": parsed["EMAIL_HOST"],
            "port": parsed["EMAIL_PORT"],
            "username": parsed["EMAIL_HOST_USER"],
            "password": parsed["EMAIL_HOST_PASSWORD"],
            "use_tls": parsed.get("EMAIL_USE_TLS", False),
            "use_ssl": parsed.get("EMAIL_USE_SSL", False),
        }
    elif backend.endswith("filebased.EmailBackend"):
        options = {"file_path": parsed["EMAIL_FILE_PATH"]}
    entry: dict[str, Any] = {"BACKEND": backend}
    cleaned = {k: v for k, v in options.items() if v not in (None, "")}
    if cleaned:
        entry["OPTIONS"] = cleaned
    return {"default": entry}
