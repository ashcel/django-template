# Example resource: `notes`

`apps/notes` is a small, complete resource that shows the project's layering end to end. Read it,
copy its shape for your first real app (`docs/adding-a-new-app.md`), then delete it.

| File | Role |
|---|---|
| `models.py` | `Note(BaseModel, OwnedModel)`: `public_id`, timestamps, `owner` |
| `selectors.py` | Read side. `notes_for(user)` returns a queryset with `select_related("owner")`, so the serializer never lazy-loads (tests run in `FETCH_RAISE`) |
| `services.py` | Write side. `archive_note` enforces a rule and raises `BusinessRuleError` (HTTP 422, `already_archived`) |
| `serializers.py` | `BaseModelSerializer` plus `PublicIdRelatedField`, so only `public_id` leaves the API |
| `filters.py` | `BaseOwnerFilterSet` (`?self=`, `?owner=`) plus `?archived=` |
| `views.py` | `NoteAPI(BaseREST)`: owner-scoped CRUD, `?search=`, and a `POST .../archive/` action that calls the service |
| `tests/` | `NoteFactory` and tests for scoping, filters, the envelope, 404 on other users' rows, and a query budget |

Endpoints (registered in `apps/api/v1/urls.py`): `/api/v1/notes/`, `/api/v1/notes/{public_id}/`,
`/api/v1/notes/{public_id}/archive/`.

Rule of thumb it demonstrates: views stay thin, selectors own `select_related`/`prefetch_related`,
services own rules and raise `apps.core.exceptions` errors, and the exception handler renders the envelope.

## Removing it

1. Delete `apps/notes/`.
2. Remove `"apps.notes"` from `LOCAL_APPS` in `config/settings/base.py`.
3. Remove the `NoteAPI` import and the `router.register("notes", ...)` line from `apps/api/v1/urls.py`.
4. Delete this file and its row in the README.

If you already applied the `notes` migration to a database, drop the table by hand or write a
migration that deletes the model before removing the app. Stamping a project with copier leaves the
example out unless you answer `keep_notes: true`.
