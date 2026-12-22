"""Channel names. A topic is what a client subscribes to; the channel is what the bus carries.

Clients never choose a channel directly. The WebSocket layer maps an authorised topic to its channel, so an
unauthorised client cannot listen to someone else's events.
"""

import uuid


def user_channel(user_id: uuid.UUID) -> str:
    """Events for one person: their notifications, delivery offers and own order updates."""
    return f"user:{user_id}"


def order_channel(order_id: uuid.UUID) -> str:
    """Status and live delivery location for one order. Visible to the customer who placed it."""
    return f"order:{order_id}"


def restaurant_channel(restaurant_id: uuid.UUID) -> str:
    """Order activity for one restaurant. Visible to its owner and staff."""
    return f"restaurant:{restaurant_id}"
