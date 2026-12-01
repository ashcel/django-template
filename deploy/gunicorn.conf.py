"""Gunicorn settings for every deployment (systemd behind Caddy, and the Docker image).

Everything is overridable by environment variable so the same file serves both. Run with
``gunicorn config.wsgi -c deploy/gunicorn.conf.py``; validate with ``--check-config``.
"""

import multiprocessing
import os

# systemd: loopback only, Caddy proxies to it. The Docker image sets GUNICORN_BIND=0.0.0.0:8000.
bind = os.environ.get("GUNICORN_BIND", f"127.0.0.1:{os.environ.get('PORT', '8000')}")

# Threaded workers. WEB_CONCURRENCY wins; otherwise cores + 1, capped so a big host does not open
# (workers x DB_POOL_MAX_SIZE) connections to Postgres by accident.
workers = int(os.environ.get("WEB_CONCURRENCY", min(multiprocessing.cpu_count() + 1, 4)))
threads = int(os.environ.get("GUNICORN_THREADS", "2"))
worker_class = "gthread"

timeout = int(os.environ.get("GUNICORN_TIMEOUT", "30"))
graceful_timeout = 30
keepalive = 5
max_requests = 2000
max_requests_jitter = 200

# The heartbeat file goes to tmpfs: on overlay filesystems (containers) the default location can stall workers.
worker_tmp_dir = "/dev/shm"  # noqa: S108

# Logs go to stdout/stderr (journald, `docker logs`). Request lines come from django-structlog, so the
# access log stays off instead of duplicating every request in a second format.
accesslog = None
errorlog = "-"
loglevel = os.environ.get("LOG_LEVEL", "info").lower()

# Only trust X-Forwarded-* from the proxy in front: Caddy on the same host, or the compose network.
forwarded_allow_ips = os.environ.get("FORWARDED_ALLOW_IPS", "127.0.0.1")
