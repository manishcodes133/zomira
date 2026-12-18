import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.inventory.models import InventoryLevel
from app.modules.menus.models import FoodCategory, MenuItem, MenuItemAddon, MenuItemAddonGroup, MenuItemVariant


def _item_options(query):  # type: ignore[no-untyped-def]
    """Every collection the menu API returns, each loaded in one query."""
    return query.options(
        selectinload(MenuItem.variants),
        selectinload(MenuItem.addon_groups).selectinload(MenuItemAddonGroup.addons),
    ).execution_options(populate_existing=True)


class MenuRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, obj: object) -> None:
        self._session.add(obj)

    async def list_tree(self, restaurant_id: uuid.UUID) -> list[FoodCategory]:
        query = (
            select(FoodCategory)
            .where(FoodCategory.restaurant_id == restaurant_id)
            .options(
                selectinload(FoodCategory.items).selectinload(MenuItem.variants),
                selectinload(FoodCategory.items)
                .selectinload(MenuItem.addon_groups)
                .selectinload(MenuItemAddonGroup.addons),
            )
            .execution_options(populate_existing=True)
            .order_by(FoodCategory.sort_order, FoodCategory.name)
        )
        result = await self._session.execute(query)
        return list(result.scalars().unique().all())

    async def inventory_for_restaurant(self, restaurant_id: uuid.UUID) -> dict[uuid.UUID, InventoryLevel]:
        result = await self._session.execute(
            select(InventoryLevel).where(InventoryLevel.restaurant_id == restaurant_id)
        )
        return {level.menu_item_id: level for level in result.scalars().all()}

    async def get_category(self, restaurant_id: uuid.UUID, category_id: uuid.UUID) -> FoodCategory | None:
        result = await self._session.execute(
            select(FoodCategory).where(FoodCategory.id == category_id, FoodCategory.restaurant_id == restaurant_id)
        )
        return result.scalar_one_or_none()

    async def category_has_items(self, category_id: uuid.UUID) -> bool:
        count = await self._session.execute(
            select(func.count()).select_from(MenuItem).where(MenuItem.food_category_id == category_id)
        )
        return int(count.scalar_one()) > 0

    async def get_item(self, restaurant_id: uuid.UUID, item_id: uuid.UUID) -> MenuItem | None:
        query = _item_options(select(MenuItem).where(MenuItem.id == item_id, MenuItem.restaurant_id == restaurant_id))
        result = await self._session.execute(query)
        return result.scalar_one_or_none()

    async def get_inventory(self, item_id: uuid.UUID) -> InventoryLevel | None:
        result = await self._session.execute(
            select(InventoryLevel)
            .where(InventoryLevel.menu_item_id == item_id)
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def get_variant(self, item_id: uuid.UUID, variant_id: uuid.UUID) -> MenuItemVariant | None:
        result = await self._session.execute(
            select(MenuItemVariant).where(MenuItemVariant.id == variant_id, MenuItemVariant.menu_item_id == item_id)
        )
        return result.scalar_one_or_none()

    async def get_addon_group(self, item_id: uuid.UUID, group_id: uuid.UUID) -> MenuItemAddonGroup | None:
        result = await self._session.execute(
            select(MenuItemAddonGroup).where(
                MenuItemAddonGroup.id == group_id,
                MenuItemAddonGroup.menu_item_id == item_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_addon(self, group_id: uuid.UUID, addon_id: uuid.UUID) -> MenuItemAddon | None:
        result = await self._session.execute(
            select(MenuItemAddon).where(MenuItemAddon.id == addon_id, MenuItemAddon.addon_group_id == group_id)
        )
        return result.scalar_one_or_none()
