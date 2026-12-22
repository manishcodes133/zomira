import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.orders.schemas import OrderOut, OrderSummaryOut, RestaurantStatusIn
from app.modules.orders.service import OrderService
from app.modules.users.models import User
from app.shared.clock import Now

router = APIRouter(prefix="/restaurants/{restaurant_id}/orders", tags=["restaurant orders"])

VIEW = Depends(require_permissions(PermissionCode.RESTAURANT_VIEW))


@router.get("", response_model=list[OrderSummaryOut], summary="Orders for one restaurant, newest first")
async def list_restaurant_orders(
    restaurant_id: uuid.UUID,
    session: DbSession,
    user: User = VIEW,
    status: list[str] = Query(default_factory=list, description="Filter by order status (repeat the parameter)"),
    limit: int = Query(default=50, ge=1, le=50),
) -> list[OrderSummaryOut]:
    return await OrderService(session).list_for_restaurant(user, restaurant_id, status, limit)


@router.get("/{order_id}", response_model=OrderOut, summary="One order for one restaurant")
async def get_restaurant_order(
    restaurant_id: uuid.UUID, order_id: uuid.UUID, session: DbSession, user: User = VIEW, now: datetime = Now
) -> OrderOut:
    return await OrderService(session).get_for_restaurant(user, restaurant_id, order_id, now)


@router.post("/{order_id}/status", response_model=OrderOut, summary="Accept, reject or advance an order")
async def update_restaurant_order(
    restaurant_id: uuid.UUID,
    order_id: uuid.UUID,
    body: RestaurantStatusIn,
    session: DbSession,
    user: User = VIEW,
    now: datetime = Now,
) -> OrderOut:
    return await OrderService(session).restaurant_update(user, restaurant_id, order_id, body, now)
