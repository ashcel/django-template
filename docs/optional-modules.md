# Optional modules

Two modules ship in-tree and are **off by default**: `apps.notifications` and `apps.media` (files).
Payments and Channels are recipes only ([Stripe](recipe-stripe-webhooks.md), [Channels](recipe-channels.md)).

## Enable

One line in `.env` (or the process environment), then migrate as usual:

```
OPTIONAL_APPS=apps.notifications,apps.media
```

Each enabled module mounts its own URLs; nothing else needs editing. The test settings install every
module that exists, so `make ci` covers them whether or not a deployment enables them.

## Remove

Delete the folder (`rm -rf apps/media`). Nothing else references it: settings only list module names that
can be imported, and the shared tests use a test-only model (`tests/sample`). `make ci` stays green.

## `apps.notifications`

Email through the Django 6.1 `MAILERS` setting (`MAILER_URL`), with a log row and a `django.tasks` job.

```python
from apps.notifications.services import send_email

send_email(user.email, "Welcome", "Thanks for joining.", kind="welcome", user=user)
```

- `EmailLog` records recipient, subject, body, `status` (`queued`, `sent`, `failed`), `attempts` and the
  last `error`. The admin shows it read-only.
- Delivery (`tasks.deliver_email`) is enqueued on commit and retries transient SMTP/OS errors up to three
  times (`apps.core.tasks.retry_on`), then marks the row `failed`. No worker ships with the template: with the
  `Dummy` backend in production the row stays `queued` until you configure a real tasks backend.
- Bodies are stored in plain text. Do not pass secrets such as one-time codes (accounts keeps its own task for those).

## `apps.media` (files)

Authenticated multipart upload with content sniffing (python-magic + filetype), per-type size limits,
image dimensions and thumbnails. Endpoints under `/api/v1/media/`:

| Method | Path | |
|---|---|---|
| `POST` | `/media/` | multipart `file`; 201 with `url`, `thumbnail_url`, `file_type`, `metadata` |
| `GET` | `/media/`, `/media/{public_id}/` | the caller's own files only |
| `DELETE` | `/media/{public_id}/` | removes the row and the stored files |

Needs `libmagic` on the host (`apt install libmagic1`); video dimensions use `ffprobe` when present.

### S3 storage

Local disk (`MEDIA_ROOT`) is the default. For S3 or an S3-compatible service, install the extra and set a bucket:

```
uv sync --extra s3
AWS_STORAGE_BUCKET_NAME=my-bucket   # plus AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_S3_REGION_NAME,
                                    # AWS_S3_ENDPOINT_URL and AWS_S3_CUSTOM_DOMAIN as needed
```

`config/settings/production.py` then switches `STORAGES["default"]` to `storages.backends.s3.S3Storage`.
