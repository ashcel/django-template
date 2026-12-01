# API conventions

- **URLs**: `/api/v1/...` through `include`; a breaking change is a new `apps/api/v2/` package.
- **Addressing**: rows are fetched by `public_id` (a UUID). The integer pk never leaves the database;
  a malformed or unknown id is the same `404`.
- **Permissions**: `IsAuthenticated` by default; opt out per view with `permission_classes = [AllowAny]`.
- **Errors**: every error uses one envelope (`apps/core/exceptions.py`):

  ```json
  {"error": {"code": "validation_error", "message": "Invalid input.",
             "fields": {"email": ["Enter a valid email address."]}, "request_id": "..."}}
  ```

  `fields` only appears for validation errors. `NotFound` is 404, `Forbidden` 403, `Conflict` 409,
  `BusinessRuleError` 422; services raise these and never build error responses by hand. Unhandled
  exceptions are a plain 500 with no internals, and Sentry captures them.
- **Lists**: `?page=&page_size=` (max 100), `?search=`, `?ordering=` (limited to `ordering_fields`) and
  the viewset's `filterset_class`. Every list endpoint needs a fixed query budget test
  (`apps/api/tests/test_query_counts.py`, `apps/notes/tests/test_notes.py`).
- **OpenAPI**: `/api/schema/` and Swagger UI at `/api/docs/`: open while `DEBUG` is on, staff only otherwise.
  Check: `uv run python manage.py spectacular --validate --fail-on-warn --file $TMPDIR/schema.yml`.
  The `ErrorEnvelope` component is always present; paths appear as viewsets are registered.
- **Layering**: views are thin; selectors (`selectors.py`) build querysets with the needed joins; services
  (`services.py`) enforce rules. See `docs/example-notes.md`.
