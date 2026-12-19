import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.cart.schemas import CartItemIn, CartItemPatch, CartOut
from app.modules.cart.service import CartService
from app.modules.users.models import User
from app.shared.clock import Now

router = APIRouter(prefix="/cart", tags=["cart"])

# Customers hold profile:read. The cart reuses it rather than adding a permission code (same decision as favourites).
CUSTOMER = Depends(require_permissions(PermissionCode.PROFILE_READ))


@router.get("", response_model=CartOut, summary="The signed-in customer's cart, checked against the live menu")
async def get_cart(session: DbSession, user: User = CUSTOMER, now: datetime = Now) -> CartOut:
    return await CartService(session).view(user, now)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT, summary="Empty the cart")
async def clear_cart(session: DbSession, user: User = CUSTOMER) -> Response:
    await CartService(session).clear(user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/items", response_model=CartOut, status_code=status.HTTP_201_CREATED, summary="Add a dish to the cart")
async def add_item(body: CartItemIn, session: DbSession, user: User = CUSTOMER, now: datetime = Now) -> CartOut:
    return await CartService(session).add_item(user, body, now)


@router.patch("/items/{line_id}", response_model=CartOut, summary="Change a line's quantity")
async def update_item(
    line_id: uuid.UUID,
    body: CartItemPatch,
    session: DbSession,
    user: User = CUSTOMER,
    now: datetime = Now,
) -> CartOut:
    return await CartService(session).update_quantity(user, line_id, body.quantity, now)


@router.delete("/items/{line_id}", response_model=CartOut, summary="Remove a line from the cart")
async def remove_item(line_id: uuid.UUID, session: DbSession, user: User = CUSTOMER, now: datetime = Now) -> CartOut:
    return await CartService(session).remove_line(user, line_id, now)
