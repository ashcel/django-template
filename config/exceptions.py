"""Application level exceptions.

These are raised anywhere in the codebase and translated into JSON responses by
``apps.api.base_api.BaseAPI.handle_exception``:

    APINotFound        -> 404
    APIAccessDenied    -> 403
    APIException       -> 400
    anything else      -> 500
"""


class APIException(Exception):
    def __init__(self, code, message):
        self.message = message
        self.code = code
        super().__init__(message)


class APIAccessDenied(APIException):
    def __init__(self, code="access_denied", message="Invalid or missing authorization"):
        super().__init__(code=code, message=message)


class APINotFound(APIException):
    def __init__(self, code="not_found", message="Resource could not be found"):
        super().__init__(code=code, message=message)


class APIConflict(APIException):
    def __init__(self, code="conflict", message="This resource already exists"):
        super().__init__(code=code, message=message)
