"""Production security block and the Django 6 built-in Content Security Policy."""

from django.utils.csp import CSP

# JSON API plus the admin and the browsable API/Swagger pages, which need inline
# styles and scripts. Tighten per project; use CSP.NONCE where templates allow it.
CSP_POLICY = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF],
    "style-src": [CSP.SELF, CSP.UNSAFE_INLINE],
    "img-src": [CSP.SELF, "data:"],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}

TRANSPORT = {
    "SECURE_SSL_REDIRECT": True,
    # Probes (container healthcheck, local curl) arrive over plain HTTP and must not be redirected.
    "SECURE_REDIRECT_EXEMPT": [r"^healthz$", r"^readyz$"],
    "SESSION_COOKIE_SECURE": True,
    "CSRF_COOKIE_SECURE": True,
    "SECURE_HSTS_SECONDS": 31536000,  # 1 year
    "SECURE_HSTS_INCLUDE_SUBDOMAINS": True,
    "SECURE_HSTS_PRELOAD": True,
    # Caddy terminates TLS and sets X-Forwarded-Proto.
    "SECURE_PROXY_SSL_HEADER": ("HTTP_X_FORWARDED_PROTO", "https"),
    "SECURE_CONTENT_TYPE_NOSNIFF": True,
    "SECURE_REFERRER_POLICY": "same-origin",
    "SECURE_CROSS_ORIGIN_OPENER_POLICY": "same-origin",
    "X_FRAME_OPTIONS": "DENY",
}
