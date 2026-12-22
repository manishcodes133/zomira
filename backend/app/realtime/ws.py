"""Authenticated WebSocket endpoint at /api/ws.

Connection rules:
- The browser's access cookie authenticates the socket. A socket from an origin not in CORS_ORIGINS is refused,
  which stops other websites from opening sockets with the visitor's cookies.
- Every connection receives its own `user` events (notifications, delivery offers) without subscribing.
- Other topics are subscribed to by name, and each subscription is authorised against the database. A client
  never names a channel directly.
- The server sends a ping every 25 seconds. Clients reconnect with backoff. A `resync` event means events were
  dropped, so the client should refetch what it shows.

Mounted outside the HTTP API router: its CSRF dependency only applies to HTTP requests.
"""

import asyncio
import contextlib
import json
import logging
import re
import uuid
from typing import Any

import jwt
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from starlette.websockets import WebSocketState

from app.api.cookies import ACCESS_COOKIE
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.exceptions import AppError
from app.core.security import decode_access_token
from app.modules.orders.models import Order
from app.modules.restaurants.access import resolve_access
from app.modules.restaurants.constants import Membership
from app.modules.users.repository import UserRepository
from app.realtime.bus import Subscription, get_bus
from app.realtime.topics import order_channel, restaurant_channel, user_channel
from app.shared.time import utc_now

logger = logging.getLogger(__name__)

router = APIRouter()

HEARTBEAT_SECONDS = 25
MAX_TOPICS = 20
TOPIC_PATTERN = re.compile(r"^(order|restaurant):([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})$")


async def _user_is_active(user_id: uuid.UUID) -> bool:
    async with get_session_factory()() as session:
        user = await UserRepository(session).get_by_id(user_id)
        return user is not None and user.is_active


async def authorize_topic(user_id: uuid.UUID, topic: str) -> str | None:
    """The channel for a topic the user may hear, or None. Checked on every subscription, never cached."""
    match = TOPIC_PATTERN.match(topic)
    if match is None:
        return None
    kind, object_id = match.group(1), uuid.UUID(match.group(2))
    async with get_session_factory()() as session:
        user = await UserRepository(session).get_by_id(user_id)
        if user is None or not user.is_active:
            return None
        if kind == "order":
            order = await session.get(Order, object_id)
            return order_channel(object_id) if order is not None and order.user_id == user.id else None
        try:
            access = await resolve_access(session, object_id, user)
        except AppError:
            return None
        # Administrators can read restaurants but are not part of their operations, so they get no live feed.
        return None if access.membership == Membership.ADMIN else restaurant_channel(object_id)


def _user_from_cookie(token: str | None) -> uuid.UUID | None:
    if not token:
        return None
    try:
        return decode_access_token(token)
    except jwt.InvalidTokenError:
        return None


class Connection:
    def __init__(self, websocket: WebSocket, user_id: uuid.UUID) -> None:
        self._ws = websocket
        self._user_id = user_id
        self._subscriptions: dict[str, tuple[Subscription, asyncio.Task[None]]] = {}
        self._send_lock = asyncio.Lock()

    async def send(self, payload: dict[str, Any]) -> None:
        async with self._send_lock:
            if self._ws.client_state == WebSocketState.CONNECTED:
                await self._ws.send_json(payload)

    async def run(self) -> None:
        await self._attach("user", user_channel(self._user_id))
        heartbeat = asyncio.create_task(self._heartbeat())
        try:
            await self.send({"type": "connected", "topic": None, "data": {}, "at": utc_now().isoformat()})
            while True:
                await self._handle(await self._ws.receive_text())
        except WebSocketDisconnect:
            pass
        finally:
            heartbeat.cancel()
            await self.close()

    async def _handle(self, raw: str) -> None:
        try:
            message = json.loads(raw)
        except json.JSONDecodeError:
            await self._error("invalid_json", "Send a JSON object.")
            return
        if not isinstance(message, dict):
            await self._error("invalid_message", "Send a JSON object.")
            return
        action = message.get("action")
        topic = message.get("topic")
        if action == "ping":
            await self.send({"type": "pong", "topic": None, "data": {}, "at": utc_now().isoformat()})
        elif action == "subscribe" and isinstance(topic, str):
            await self._subscribe(topic)
        elif action == "unsubscribe" and isinstance(topic, str):
            await self._unsubscribe(topic)
        else:
            await self._error("unknown_action", "Use subscribe, unsubscribe or ping.")

    async def _subscribe(self, topic: str) -> None:
        if topic in self._subscriptions:
            await self.send({"type": "subscribed", "topic": topic, "data": {}, "at": utc_now().isoformat()})
            return
        if len(self._subscriptions) > MAX_TOPICS:
            await self._error("too_many_topics", f"A connection can follow at most {MAX_TOPICS} topics.", topic)
            return
        channel = await authorize_topic(self._user_id, topic)
        if channel is None:
            await self._error("forbidden", "You cannot follow this topic.", topic)
            return
        await self._attach(topic, channel)
        await self.send({"type": "subscribed", "topic": topic, "data": {}, "at": utc_now().isoformat()})

    async def _unsubscribe(self, topic: str) -> None:
        if topic == "user":
            await self._error("forbidden", "Your personal feed cannot be switched off.", topic)
            return
        entry = self._subscriptions.pop(topic, None)
        if entry is not None:
            await self._release(*entry)
        await self.send({"type": "unsubscribed", "topic": topic, "data": {}, "at": utc_now().isoformat()})

    async def _attach(self, topic: str, channel: str) -> None:
        subscription = await get_bus().subscribe(channel)
        task = asyncio.create_task(self._pump(topic, subscription))
        self._subscriptions[topic] = (subscription, task)

    async def _pump(self, topic: str, subscription: Subscription) -> None:
        while True:
            event = await subscription.get()
            await self.send(
                {"type": event.get("type"), "topic": topic, "data": event.get("data", {}), "at": event.get("at")}
            )

    async def _release(self, subscription: Subscription, task: asyncio.Task[None]) -> None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task
        with contextlib.suppress(Exception):
            await subscription.close()

    async def _heartbeat(self) -> None:
        while True:
            await asyncio.sleep(HEARTBEAT_SECONDS)
            await self.send({"type": "ping", "topic": None, "data": {}, "at": utc_now().isoformat()})

    async def _error(self, code: str, message: str, topic: str | None = None) -> None:
        await self.send({"type": "error", "topic": topic, "data": {"code": code, "message": message}, "at": utc_now().isoformat()})

    async def close(self) -> None:
        for subscription, task in list(self._subscriptions.values()):
            await self._release(subscription, task)
        self._subscriptions.clear()


@router.websocket("/ws")
async def realtime(websocket: WebSocket) -> None:
    origin = websocket.headers.get("origin")
    if origin is not None and origin not in get_settings().cors_origins:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    user_id = _user_from_cookie(websocket.cookies.get(ACCESS_COOKIE))
    if user_id is None or not await _user_is_active(user_id):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await websocket.accept()
    await Connection(websocket, user_id).run()
