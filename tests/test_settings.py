"""Settings contract: what each environment module requires, provides and refuses.

Each case runs in a fresh interpreter with an explicit environment. Settings are
module-level constants evaluated at import, so an in-process check would see
whatever the test session already loaded.
"""

import json
import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

import pytest

BASE_DIR = Path(__file__).resolve().parent.parent
LONG_KEY = "k" * 20 + "Zq9" * 10 + "-prod-secret-0123456789"

PROD_ENV = {
    "DJANGO_SETTINGS_MODULE": "config.settings.production",
    "SECRET_KEY": LONG_KEY,
    "ALLOWED_HOSTS": "example.com",
    "DATABASE_URL": "postgres://u:p@localhost/db",
    "CSRF_TRUSTED_ORIGINS": "https://example.com",
}

DUMP = (
    "import json, django; django.setup(); from django.conf import settings as s; "
    "print(json.dumps({k: getattr(s, k) for k in KEYS}, default=str))"
)


def run(env: dict[str, str], code: str = "import django; django.setup()", *args: str):
    keep = ("PATH", "HOME", "LANG", "VIRTUAL_ENV")
    # COVERAGE_* lets coverage's subprocess patch measure the child interpreter.
    clean = {k: v for k, v in os.environ.items() if k in keep or k.startswith("COVERAGE_")}
    clean["ENV_FILE"] = os.devnull  # never pick up a developer's .env
    clean.update(env)
    return subprocess.run(  # noqa: S603
        [sys.executable, "-c", code, *args],
        cwd=BASE_DIR,
        env=clean,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def dump(env: dict[str, str], *keys: str) -> dict:
    result = run(env, f"KEYS = {list(keys)!r}\n{DUMP}")
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize("missing", ["SECRET_KEY", "ALLOWED_HOSTS", "DATABASE_URL"])
def test_production_without_required_variable_fails(missing):
    env = {k: v for k, v in PROD_ENV.items() if k != missing}
    result = run(env)
    assert result.returncode != 0
    assert "ImproperlyConfigured" in result.stderr
    assert missing in result.stderr


def test_production_rejects_non_postgres_database_url():
    result = run({**PROD_ENV, "DATABASE_URL": "sqlite:///db.sqlite3"})
    assert result.returncode != 0
    assert "postgres" in result.stderr


def test_production_check_deploy_is_clean():
    result = run(
        PROD_ENV,
        "import django; django.setup()\n"
        "from django.core.management import call_command\n"
        "call_command('check', deploy=True, fail_level='WARNING')",
    )
    assert result.returncode == 0, result.stderr


def test_production_values():
    cfg = dump(
        PROD_ENV,
        "DEBUG",
        "DATABASES",
        "CACHES",
        "MAILERS",
        "TASKS",
        "SECURE_SSL_REDIRECT",
        "CORS_ALLOW_ALL_ORIGINS",
        "CORS_ALLOWED_ORIGINS",
        "CSRF_TRUSTED_ORIGINS",
        "MIDDLEWARE",
    )
    db = cfg["DATABASES"]["default"]
    assert cfg["DEBUG"] is False
    assert db["ENGINE"] == "django.db.backends.postgresql"
    assert db["OPTIONS"]["pool"]["max_size"] == 10
    assert db["CONN_HEALTH_CHECKS"] is True
    assert db["ATOMIC_REQUESTS"] is False
    assert cfg["CACHES"]["default"]["BACKEND"].endswith("DatabaseCache")
    assert cfg["MAILERS"]["default"]["BACKEND"].endswith("smtp.EmailBackend")
    assert cfg["TASKS"]["default"]["BACKEND"].endswith("DummyBackend")
    assert cfg["SECURE_SSL_REDIRECT"] is True
    assert cfg["CORS_ALLOW_ALL_ORIGINS"] is False
    assert cfg["CORS_ALLOWED_ORIGINS"] == []  # separate from CSRF, never derived from hosts
    assert cfg["CSRF_TRUSTED_ORIGINS"] == ["https://example.com"]
    middleware = cfg["MIDDLEWARE"]
    assert middleware[middleware.index("django.middleware.security.SecurityMiddleware") + 1].startswith("whitenoise")
    assert "django.middleware.csp.ContentSecurityPolicyMiddleware" in middleware


def test_mailer_url_maps_to_mailers_without_email_settings():
    cfg = dump(
        {**PROD_ENV, "MAILER_URL": "smtp+tls://bob:s3cret@mail.example.com:587"},
        "MAILERS",
    )
    assert cfg["MAILERS"] == {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": "mail.example.com",
                "port": 587,
                "username": "bob",
                "password": "s3cret",
                "use_tls": True,
                "use_ssl": False,
            },
        }
    }


def test_cache_url_selects_backend():
    cfg = dump({**PROD_ENV, "CACHE_URL": "rediscache://localhost:6379/1"}, "CACHES")
    assert cfg["CACHES"]["default"]["BACKEND"] == "django.core.cache.backends.redis.RedisCache"


def test_sentry_is_inert_without_dsn():
    result = run(
        PROD_ENV,
        "import django; django.setup(); import sentry_sdk; print(sentry_sdk.get_client().is_active())",
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().splitlines()[-1] == "False"


def test_sentry_initialises_with_dsn():
    result = run(
        {**PROD_ENV, "SENTRY_DSN": "https://public@o0.ingest.sentry.io/1"},
        "import django; django.setup(); import sentry_sdk; print(sentry_sdk.get_client().is_active())",
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().splitlines()[-1] == "True"


def test_production_logs_are_json():
    result = run(
        PROD_ENV,
        "import django; django.setup(); import structlog; structlog.get_logger('t').info('hello', answer=42)",
    )
    assert result.returncode == 0, result.stderr
    line = json.loads(result.stderr.strip().splitlines()[-1])
    assert line["event"] == "hello"
    assert line["answer"] == 42
    assert line["level"] == "info"


def test_local_defaults_are_safe_for_development_only():
    cfg = dump(
        {"DJANGO_SETTINGS_MODULE": "config.settings.local"},
        "DEBUG",
        "MAILERS",
        "TASKS",
        "DATABASES",
        "CORS_ALLOW_ALL_ORIGINS",
    )
    assert cfg["DEBUG"] is True
    assert cfg["CORS_ALLOW_ALL_ORIGINS"] is True
    assert cfg["MAILERS"]["default"]["BACKEND"].endswith("console.EmailBackend")
    assert cfg["TASKS"]["default"]["BACKEND"].endswith("ImmediateBackend")
    assert cfg["DATABASES"]["default"]["NAME"] == "django_template_dev"


def test_no_legacy_settings_selector():
    assert not (BASE_DIR / "config" / "settings" / "development.py").exists()
    result = run(
        {"DJANGO_SETTINGS_MODULE": "config.settings.local", "DJANGO_ENV": "production"},
        DUMP.replace("KEYS", "['DEBUG']"),
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout.strip().splitlines()[-1]) == {"DEBUG": True}


def test_production_does_not_redirect_health_probes():
    cfg = dump(PROD_ENV, "SECURE_SSL_REDIRECT", "SECURE_REDIRECT_EXEMPT")
    assert cfg["SECURE_SSL_REDIRECT"] is True
    assert cfg["SECURE_REDIRECT_EXEMPT"] == [r"^healthz$", r"^readyz$"]


def test_optional_modules_are_off_by_default():
    cfg = dump(PROD_ENV, "INSTALLED_APPS")
    assert "apps.media" not in cfg["INSTALLED_APPS"]
    assert "apps.notifications" not in cfg["INSTALLED_APPS"]


@pytest.mark.skipif(
    find_spec("apps.media") is None or find_spec("apps.notifications") is None,
    reason="an optional module was deleted",
)
def test_optional_apps_env_enables_modules_and_mounts_urls():
    env = {**PROD_ENV, "OPTIONAL_APPS": "apps.notifications,apps.media"}
    cfg = dump(env, "INSTALLED_APPS")
    assert {"apps.media", "apps.notifications"} <= set(cfg["INSTALLED_APPS"])
    code = "import django; django.setup(); from django.urls import resolve; print(resolve('/api/v1/media/').url_name)"
    result = run(env, code)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().endswith("media-list")
    off = run(PROD_ENV, code)
    assert off.returncode != 0
    assert "Resolver404" in off.stderr


def test_s3_storage_needs_a_bucket():
    assert dump(PROD_ENV, "STORAGES")["STORAGES"]["default"]["BACKEND"].endswith("FileSystemStorage")
    s3 = dump({**PROD_ENV, "AWS_STORAGE_BUCKET_NAME": "bucket"}, "STORAGES")
    assert s3["STORAGES"]["default"]["BACKEND"] == "storages.backends.s3.S3Storage"
