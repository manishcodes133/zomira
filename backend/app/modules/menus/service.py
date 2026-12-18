import logging
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.storage.base import ObjectStorage
from app.modules.menus.errors import (
    CategoryNotEmptyError,
    ImageTooLargeError,
    MenuNameTakenError,
    UnsupportedImageError,
)
from app.modules.menus.models import FoodCategory, MenuItem
from app.modules.menus.repository import MenuRepository
from app.modules.menus.schemas import (
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
    CategoryWithItems,
    ItemCreate,
    ItemOut,
    ItemUpdate,
    MenuOut,
    category_out,
    item_out,
)
from app.core.exceptions import NotFoundError
from app.modules.restaurants.access import resolve_access
from app.modules.restaurants.errors import InvalidReferenceError
from app.modules.users.models import User
from app.shared.images import MAX_IMAGE_BYTES, detect_image

logger = logging.getLogger(__name__)

_UNIQUE_VIOLATION = "23505"


async def commit_or_name_taken(session: AsyncSession, entity: str) -> None:
    """Commits, translating a unique-name violation into 409. Other integrity errors are re-raised."""
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if getattr(exc.orig, "sqlstate", None) == _UNIQUE_VIOLATION:
            raise MenuNameTakenError(entity) from exc
        raise


class MenuService:
    """Menu CRUD for one restaurant. Every method checks restaurant access first, then scopes every lookup to it."""

    def __init__(self, session: AsyncSession, storage: ObjectStorage) -> None:
        self._session = session
        self._storage = storage
        self._repo = MenuRepository(session)

    # ---- Reads ----------------------------------------------------------------

    async def tree(self, restaurant_id: uuid.UUID, user: User) -> MenuOut:
        await resolve_access(self._session, restaurant_id, user)
        return await self.public_tree(restaurant_id)

    async def public_tree(self, restaurant_id: uuid.UUID) -> MenuOut:
        """The menu without an access check. Callers must have verified the restaurant is publicly visible."""
        categories = await self._repo.list_tree(restaurant_id)
        inventory = await self._repo.inventory_for_restaurant(restaurant_id)
        out: list[CategoryWithItems] = []
        for category in categories:
            items = sorted(category.items, key=lambda item: (item.sort_order, item.name))
            out.append(
                CategoryWithItems(
                    **category_out(category).model_dump(),
                    items=[item_out(item, inventory.get(item.id), self._storage) for item in items],
                )
            )
        return MenuOut(categories=out)

    async def item(self, restaurant_id: uuid.UUID, item_id: uuid.UUID) -> ItemOut:
        """Reloads one item with its inventory. Used to return the fresh state after a write."""
        loaded = await self._repo.get_item(restaurant_id, item_id)
        if loaded is None:
            raise NotFoundError("Menu item not found.")
        inventory = await self._repo.get_inventory(item_id)
        return item_out(loaded, inventory, self._storage)

    # ---- Categories -----------------------------------------------------------

    async def create_category(self, restaurant_id: uuid.UUID, user: User, body: CategoryCreate) -> CategoryOut:
        await resolve_access(self._session, restaurant_id, user, write=True)
        category = FoodCategory(restaurant_id=restaurant_id, name=body.name, sort_order=body.sort_order)
        self._repo.add(category)
        await commit_or_name_taken(self._session, "menu category")
        return category_out(category)

    async def update_category(
        self, restaurant_id: uuid.UUID, category_id: uuid.UUID, user: User, body: CategoryUpdate
    ) -> CategoryOut:
        await resolve_access(self._session, restaurant_id, user, write=True)
        category = await self._require_category(restaurant_id, category_id)
        for field, value in body.model_dump(exclude_unset=True).items():
            setattr(category, field, value)
        await commit_or_name_taken(self._session, "menu category")
        return category_out(category)

    async def delete_category(self, restaurant_id: uuid.UUID, category_id: uuid.UUID, user: User) -> None:
        await resolve_access(self._session, restaurant_id, user, write=True)
        category = await self._require_category(restaurant_id, category_id)
        if await self._repo.category_has_items(category.id):
            raise CategoryNotEmptyError()
        await self._session.delete(category)
        await self._session.commit()

    # ---- Items ----------------------------------------------------------------

    async def create_item(self, restaurant_id: uuid.UUID, user: User, body: ItemCreate) -> ItemOut:
        await resolve_access(self._session, restaurant_id, user, write=True)
        await self._require_category(restaurant_id, body.food_category_id)
        item = MenuItem(
            restaurant_id=restaurant_id,
            food_category_id=body.food_category_id,
            name=body.name,
            description=body.description or None,
            food_type=body.food_type,
            base_price=body.base_price,
            is_available=body.is_available,
            sort_order=body.sort_order,
        )
        self._repo.add(item)
        await self._session.commit()
        return await self.item(restaurant_id, item.id)

    async def update_item(
        self, restaurant_id: uuid.UUID, item_id: uuid.UUID, user: User, body: ItemUpdate
    ) -> ItemOut:
        await resolve_access(self._session, restaurant_id, user, write=True)
        item = await self.require_item(restaurant_id, item_id)
        changes = body.model_dump(exclude_unset=True)
        if "food_category_id" in changes:
            await self._require_category(restaurant_id, changes["food_category_id"])
        if "description" in changes:
            changes["description"] = changes["description"] or None
        for field, value in changes.items():
            setattr(item, field, value)
        await self._session.commit()
        return await self.item(restaurant_id, item_id)

    async def delete_item(self, restaurant_id: uuid.UUID, item_id: uuid.UUID, user: User) -> None:
        await resolve_access(self._session, restaurant_id, user, write=True)
        item = await self.require_item(restaurant_id, item_id)
        old_key = item.image_key
        await self._session.delete(item)
        await self._session.commit()
        if old_key:
            await self._delete_object_quietly(old_key)

    # ---- Images ---------------------------------------------------------------

    async def set_image(self, restaurant_id: uuid.UUID, item_id: uuid.UUID, user: User, data: bytes) -> ItemOut:
        await resolve_access(self._session, restaurant_id, user, write=True)
        # The route reads at most MAX_IMAGE_BYTES + 1 bytes, so an oversized upload is detected without loading it all.
        if len(data) > MAX_IMAGE_BYTES:
            raise ImageTooLargeError(MAX_IMAGE_BYTES // (1024 * 1024))
        detected = detect_image(data)
        if detected is None:
            raise UnsupportedImageError()
        item = await self.require_item(restaurant_id, item_id)

        key = f"menu/{restaurant_id}/{item.id}/{uuid.uuid4().hex}.{detected.extension}"
        await self._storage.put(key, data, detected.content_type)
        old_key = item.image_key
        item.image_key = key
        try:
            await self._session.commit()
        except Exception:
            # The database write failed, so the new object is unreferenced: remove it rather than leak it.
            await self._delete_object_quietly(key)
            raise
        if old_key:
            await self._delete_object_quietly(old_key)
        return await self.item(restaurant_id, item_id)

    async def remove_image(self, restaurant_id: uuid.UUID, item_id: uuid.UUID, user: User) -> ItemOut:
        await resolve_access(self._session, restaurant_id, user, write=True)
        item = await self.require_item(restaurant_id, item_id)
        old_key = item.image_key
        item.image_key = None
        await self._session.commit()
        if old_key:
            await self._delete_object_quietly(old_key)
        return await self.item(restaurant_id, item_id)

    # ---- Helpers --------------------------------------------------------------

    async def _require_category(self, restaurant_id: uuid.UUID, category_id: uuid.UUID) -> FoodCategory:
        category = await self._repo.get_category(restaurant_id, category_id)
        if category is None:
            raise InvalidReferenceError("food categories")
        return category

    async def require_item(self, restaurant_id: uuid.UUID, item_id: uuid.UUID) -> MenuItem:
        item = await self._repo.get_item(restaurant_id, item_id)
        if item is None:
            raise NotFoundError("Menu item not found.")
        return item

    async def _delete_object_quietly(self, key: str) -> None:
        # Failing to delete an orphaned image must not fail the user's request. It is logged for cleanup.
        try:
            await self._storage.delete(key)
        except Exception:
            logger.warning("Could not delete storage object %s; it is orphaned", key, exc_info=True)
