"""Settings package.

Pick exactly one module per process with ``DJANGO_SETTINGS_MODULE``:

- ``config.settings.local``       developer machine (default for ``manage.py``)
- ``config.settings.test``        pytest
- ``config.settings.production``  deployed; the default for WSGI/ASGI, nothing has a fallback

Shared values live in ``base``; reusable blocks live in ``components/``.
"""
