# Recipe: Channels (WebSockets)

Not in-tree. `config/asgi.py` already exists, so adding Channels is a routing change.

```bash
uv add channels channels-redis daphne
```

1. Add `"daphne"` first in `INSTALLED_APPS` only if you want `runserver` to serve ASGI; with gunicorn use the
   uvicorn worker (`uv add uvicorn`, `-k uvicorn.workers.UvicornWorker` in `deploy/gunicorn.conf.py`).
2. Layers need Redis: `CHANNEL_LAYERS = {"default": {"BACKEND": "channels_redis.core.RedisChannelLayer", "CONFIG": {"hosts": [env("REDIS_URL")]}}}`.
   Local and test can use `channels.layers.InMemoryChannelLayer`. `compose.yaml` already ships a Redis service.
3. Wire the router in `config/asgi.py`, keeping the HTTP app and authenticating the socket yourself.
   Browsers cannot set an `Authorization` header on a WebSocket, so take a short-lived JWT from the query string or first message
   and validate it with `apps.api.authentication.JWTAuthentication`.

```python
# config/asgi.py
import os

from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")
django_asgi = get_asgi_application()  # must run before importing app routing

from apps.chat.routing import websocket_urlpatterns  # noqa: E402

application = ProtocolTypeRouter({"http": django_asgi, "websocket": URLRouter(websocket_urlpatterns)})
```

```python
# apps/chat/consumers.py
from channels.generic.websocket import AsyncJsonWebsocketConsumer


class ChatConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self) -> None:
        if not self.scope.get("user") or self.scope["user"].is_anonymous:
            await self.close(code=4401)
            return
        await self.channel_layer.group_add("room", self.channel_name)
        await self.accept()

    async def receive_json(self, content: dict, **kwargs) -> None:
        await self.channel_layer.group_send("room", {"type": "chat.message", "text": content["text"]})

    async def chat_message(self, event: dict) -> None:
        await self.send_json({"text": event["text"]})
```

Tests: `pytest-asyncio` with `channels.testing.WebsocketCommunicator`, using the in-memory layer.
Docs: https://channels.readthedocs.io/
