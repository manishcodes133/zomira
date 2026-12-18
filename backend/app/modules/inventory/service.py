import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.storage.base import ObjectStorage
from app.modules.inventory.models import InventoryLevel
from app.modules.menus.repository import MenuRepository
from app.modules.menus.schemas import InventoryUpdate, ItemOut
from app.modules.menus.service import MenuService
from app.modules.restaurants.access import resolve_access
from app.modules.users.models import User


class InventoryService:
    def __init__(self, session: AsyncSession, storage: ObjectStorage) -> None:
        self._session = session
        self._repo = MenuRepository(session)
        self._menu = MenuService(session, storage)

    async def set_level(
        self, restaurant_id: uuid.UUID, item_id: uuid.UUID, user: User, body: InventoryUpdate
    ) -> ItemOut:
        await resolve_access(self._session, restaurant_id, user, write=True)
        item = await self._menu.require_item(restaurant_id, item_id)
        level = await self._repo.get_inventory(item.id)
        if level is None:
            level = InventoryLevel(restaurant_id=restaurant_id, menu_item_id=item.id)
            self._session.add(level)
        level.quantity = body.quantity
        level.low_stock_threshold = body.low_stock_threshold
        await self._session.commit()
        return await self._menu.item(restaurant_id, item_id)
