"""Base viewset every API in this project inherits from.

What it adds on top of DRF's ``GenericViewSet``:

* ``REQUIRES_AUTH`` — a class flag that maps onto DRF permission classes, so
  ``permission_classes`` still works if you want finer control.
* ``ENTITLEMENTS`` — a set of strings the caller's account must hold.
* Exception handling that turns ``config.exceptions`` into JSON bodies of the
  shape ``{"error": ..., "code": ...}`` and logs the request with secrets
  stripped out.
* ``get_instance()`` — fetch by public ``uid``, never by pk.
"""

import logging
import traceback

from django.utils.timezone import now
from rest_framework import response, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.api.authentication import JWTAuthentication, SessionAuthentication
from apps.api.methods import clean_sensitive_data
from config import exceptions
from config.exceptions import APIAccessDenied, APINotFound

log = logging.getLogger(__name__)


class BaseAPI(viewsets.GenericViewSet):
    authentication_classes = [JWTAuthentication, SessionAuthentication]

    #: When True every action requires an authenticated caller.
    REQUIRES_AUTH = False

    #: Entitlement strings the caller's account must have. Only checked when
    #: REQUIRES_AUTH is True.
    ENTITLEMENTS = set()

    #: None means "derive from REQUIRES_AUTH". Set it on a subclass — e.g.
    #: ``permission_classes = [IsOwnerOrReadOnly]`` — to take full control.
    permission_classes = None

    def get_permissions(self):
        if self.permission_classes is None:
            return [IsAuthenticated()] if self.REQUIRES_AUTH else [AllowAny()]

        return [permission() for permission in self.permission_classes]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)

        if self.REQUIRES_AUTH:
            self._check_auth(request=request)

            if self.ENTITLEMENTS:
                self._check_entitlements(request=request)

    def _check_auth(self, request):
        if request.user.is_anonymous:
            raise APIAccessDenied("no_auth", "Missing authentication credentials")

        # Track activity without touching auto_now fields we don't own.
        account = getattr(request.user, "account", None)
        if account:
            account.last_activity = now()
            account.save(update_fields=["last_activity"])

    def _check_entitlements(self, request):
        entitlements = set(getattr(request.user.account, "entitlements", []) or [])

        if not self.ENTITLEMENTS.issubset(entitlements):
            raise APIAccessDenied("missing_entitlements", f"Missing entitlements: {sorted(self.ENTITLEMENTS)}")

    def handle_exception(self, exc):
        self._log_exception(exc)

        try:
            return super().handle_exception(exc)
        except exceptions.APINotFound as e:
            return response.Response({"error": e.message, "code": e.code}, status=404)
        except exceptions.APIAccessDenied as e:
            return response.Response({"error": e.message, "code": e.code}, status=403)
        except exceptions.APIConflict as e:
            return response.Response({"error": e.message, "code": e.code}, status=409)
        except exceptions.APIException as e:
            return response.Response({"error": e.message, "code": e.code}, status=400)
        except Exception:
            log.exception("unhandled api exception path=%s", self.request.path)
            return response.Response({"error": "Something went wrong.", "code": "unknown"}, status=500)

    def _log_exception(self, exc):
        tb = traceback.TracebackException.from_exception(exc)

        get_data = clean_sensitive_data(dict(self.request.GET))

        # Body may be a list (bulk insert) or a dict.
        data = self.request.data
        if isinstance(data, list):
            post_data = [clean_sensitive_data(dict(d)) for d in data]
        else:
            post_data = clean_sensitive_data(dict(data))

        log.error(
            "Exception=%s api=%s method=%s user=%s data=%s path=%s query=%s",
            "".join(tb.format()),
            self.get_view_name(),
            self.request.method,
            getattr(self.request.user, "username", None),
            post_data,
            self.request.path,
            get_data,
        )

    def get_instance(self, model, pk, *queries, **kwqueries):
        """Look a row up by its public ``uid``, 404-ing the API way."""
        try:
            return model.objects.get(*queries, uid=pk, **kwqueries)
        except model.DoesNotExist:
            raise APINotFound()


class AdminOnlyAPI(BaseAPI):
    """Superuser-only endpoints. Every call is logged with the caller."""

    REQUIRES_AUTH = True

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)

        log.info(
            "admin-only api called user=%s path=%s method=%s",
            request.user.pk,
            request.path,
            request.method,
        )

        if not request.user.is_superuser:
            raise APIAccessDenied("access_denied", "Invalid authentication credentials")
