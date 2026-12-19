import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.cart.models import Cart, CartItem
from app.modules.menus.models import MenuItem, MenuItemAddonGroup
from app.modules.restaurants.models import Restaurant


def _cart_options(query):  # type: ignore[no-untyped-def]
    """Everything the cart view and checkout need, each collection loaded in a fixed number of queries."""
    return query.options(
        selectinload(Cart.restaurant).selectinload(Restaurant.operating_hours),
        selectinload(Cart.items).selectinload(CartItem.menu_item).selectinload(MenuItem.variants),
        selectinload(Cart.items)
        .selectinload(CartItem.menu_item)
        .selectinload(MenuItem.addon_groups)
        .selectinload(MenuItemAddonGroup.addons),
        selectinload(Cart.items).selectinload(CartItem.variant),
        selectinload(Cart.items).selectinload(CartItem.addons),
    ).execution_options(populate_existing=True)


class CartRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def ensure_row(self, user_id: uuid.UUID, restaurant_id: uuid.UUID) -> None:
        """Creates the user's cart if none exists. Concurrent requests cannot create two carts."""
        statement = (
            insert(Cart)
            .values(id=uuid.uuid4(), user_id=user_id, restaurant_id=restaurant_id)
            .on_conflict_do_nothing(index_elements=["user_id"])
        )
        await self._session.execute(statement)

    async def load_for_user(self, user_id: uuid.UUID, *, lock: bool = False) -> Cart | None:
        query = _cart_options(select(Cart).where(Cart.user_id == user_id))
        if lock:
            query = query.with_for_update(of=Cart)
        result = await self._session.execute(query)
        return result.scalar_one_or_none()

    async def menu_item(self, item_id: uuid.UUID) -> MenuItem | None:
        query = (
            select(MenuItem)
            .where(MenuItem.id == item_id)
            .options(
                selectinload(MenuItem.variants),
                selectinload(MenuItem.addon_groups).selectinload(MenuItemAddonGroup.addons),
            )
        )
        result = await self._session.execute(query)
        return result.scalar_one_or_none()

    async def line_count(self, cart_id: uuid.UUID) -> int:
        result = await self._session.execute(select(func.count()).select_from(CartItem).where(CartItem.cart_id == cart_id))
        return int(result.scalar_one())

    async def delete_cart(self, cart_id: uuid.UUID) -> None:
        await self._session.execute(delete(Cart).where(Cart.id == cart_id))

    async def restaurant_name(self, restaurant_id: uuid.UUID) -> str:
        result = await self._session.execute(select(Restaurant.name).where(Restaurant.id == restaurant_id))
        return result.scalar_one()
