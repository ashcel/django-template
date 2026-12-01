# Recipe: Stripe webhooks (payments seam)

Payments are not in-tree. This is the seam to build one on: verify the signature, dedupe by event id, do the work in a task.
Add `uv add stripe`, then a `payments` app (see `docs/adding-a-new-app.md`).

## Model: one row per processed event

```python
# apps/payments/models.py
from django.db import models

from apps.core.models import TimeStampedModel


class StripeEvent(TimeStampedModel):
    event_id = models.CharField(max_length=255, unique=True)  # evt_...
    type = models.CharField(max_length=100)
    processed_at = models.DateTimeField(null=True, blank=True)
```

## Service: dedupe, then enqueue

```python
# apps/payments/services.py
from django.db import IntegrityError, transaction

from apps.payments.models import StripeEvent
from apps.payments.tasks import handle_stripe_event


def record_event(event: dict) -> bool:
    """True when the event is new. A replayed event hits the unique constraint and is ignored."""
    try:
        with transaction.atomic():
            StripeEvent.objects.create(event_id=event["id"], type=event["type"])
            transaction.on_commit(lambda: handle_stripe_event.enqueue(event_id=event["id"]))
    except IntegrityError:
        return False
    return True
```

The task loads the row, switches on `type`, and sets `processed_at`. Keep it idempotent: Stripe retries
for days and may deliver out of order. Fetch current state from the API instead of trusting payload order.

## View: verify the signature on the raw body

```python
# apps/payments/views.py
import stripe
from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.payments import services


@csrf_exempt  # Stripe cannot send a CSRF token; the signature is the authentication
@require_POST
def stripe_webhook(request: HttpRequest) -> HttpResponse:
    try:
        event = stripe.Webhook.construct_event(
            request.body, request.headers.get("Stripe-Signature", ""), settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.SignatureVerificationError):
        return HttpResponse(status=400)
    services.record_event(event)
    return HttpResponse(status=200)  # 200 for duplicates too, or Stripe keeps retrying
```

Mount it outside DRF (`path("webhooks/stripe/", stripe_webhook)` in `config/urls.py`) so no authentication or
throttle classes apply. Read `STRIPE_WEBHOOK_SECRET` with `env("STRIPE_WEBHOOK_SECRET")` in settings and add it to `.env.example`.
Production uses `DummyBackend`, so configure a real `TASKS` backend (or call the handler inline) before relying on the task.

## Tests

Build a signed payload with a test secret instead of mocking Stripe:

```python
import json, time
import stripe


def signed(payload: dict, secret: str) -> dict:
    body = json.dumps(payload)
    ts = int(time.time())
    sig = stripe.WebhookSignature._compute_signature(f"{ts}.{body}", secret)
    return {"data": body, "content_type": "application/json", "HTTP_STRIPE_SIGNATURE": f"t={ts},v1={sig}"}
```

Assert: a valid event returns 200 and creates one `StripeEvent`; the same event twice still creates one; a bad signature returns 400 and creates none.
