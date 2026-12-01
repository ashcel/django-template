"""Container healthcheck: GET /healthz on the local gunicorn and exit 0 or 1.

Sends the first ALLOWED_HOSTS entry as the Host header, because Django answers 400 to hosts it does not
allow and the probe arrives as 127.0.0.1. Standard library only, so it needs nothing beyond Python.
"""

import os
import sys
import urllib.request

port = os.environ.get("PORT", "8000")
host = os.environ.get("ALLOWED_HOSTS", "localhost").split(",")[0].strip().lstrip(".*") or "localhost"
request = urllib.request.Request(f"http://127.0.0.1:{port}/healthz", headers={"Host": host})  # noqa: S310

try:
    with urllib.request.urlopen(request, timeout=3) as response:  # noqa: S310
        sys.exit(0 if response.status == 200 else 1)
except Exception:
    sys.exit(1)
