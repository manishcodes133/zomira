import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.storage.base import ObjectStorage
from app.core.exceptions import NotFoundError
from app.modules.menus.errors import InvalidAddonRuleError
from app.modules.menus.models import MenuItemAddon, MenuItemAddonGroup, MenuItemVariant
from app.modules.menus.repository import MenuRepository
from app.modules.menus.schemas import (
    AddonCreate,
    AddonGroupCreate,
    AddonGroupUpdate,
    AddonUpdate,
    ItemOut,
    VariantCreate,
    VariantUpdate,
)
from app.modules.menus.service import MenuService, commit_or_name_taken
from app.modules.restaurants.access import resolve_access
from app.modules.users.models import User


class MenuOptionsService:
    """Variants, add-on groups and add-ons. Each child is reached only through its item, so scope is enforced."""

    def __init__(self, session: AsyncSession, storage: ObjectStorage) -> None:
        self._session = session
        self._repo = MenuRepository(session)
        self._menu = MenuService(session, storage)

    async def _item_for_write(self, restaurant_id: uuid.UUID, item_id: uuid.UUID, user: User):  # type: ignore[no-untyped-def]
        await resolve_access(self._session, restaurant_id, user, write=True)
        return await self._menu.require_item(restaurant_id, item_id)

    async def _result(self, restaurant_id: uuid.UUID, item_id: uuid.UUID) -> ItemOut:
        return await self._menu.item(restaurant_id, item_id)

    # ---- Variants -------------------------------------------------------------

    async def create_variant(
        self, restaurant_id: uuid.UUID, item_id: uuid.UUID, user: User, body: VariantCreate
    ) -> ItemOut:
        item = await self._item_for_write(restaurant_id, item_id, user)
        self._repo.add(
            MenuItemVariant(
                menu_item_id=item.id,
                name=body.name,
                price_delta=body.price_delta,
                is_available=body.is_available,
                sort_order=body.sort_order,
            )
        )
        await commit_or_name_taken(self._session, "variant")
        return await self._result(restaurant_id, item_id)

    async def update_variant(
        self, restaurant_id: uuid.UUID, item_id: uuid.UUID, variant_id: uuid.UUID, user: User, body: VariantUpdate
    ) -> ItemOut:
        await self._item_for_write(restaurant_id, item_id, user)
        variant = await self._repo.get_variant(item_id, variant_id)
        if variant is None:
            raise NotFoundError("Variant not found.")
        for field, value in body.model_dump(exclude_unset=True).items():
            setattr(variant, field, value)
        await commit_or_name_taken(self._session, "variant")
        return await self._result(restaurant_id, item_id)

    async def delete_variant(
        self, restaurant_id: uuid.UUID, item_id: uuid.UUID, variant_id: uuid.UUID, user: User
    ) -> None:
        await self._item_for_write(restaurant_id, item_id, user)
        variant = await self._repo.get_variant(item_id, variant_id)
        if variant is None:
            raise NotFoundError("Variant not found.")
        await self._session.delete(variant)
        await self._session.commit()

    # ---- Add-on groups --------------------------------------------------------

    async def create_addon_group(
        self, restaurant_id: uuid.UUID, item_id: uuid.UUID, user: User, body: AddonGroupCreate
    ) -> ItemOut:
        item = await self._item_for_write(restaurant_id, item_id, user)
        if body.min_select > body.max_select:
            raise InvalidAddonRuleError()
        self._repo.add(
            MenuItemAddonGroup(
                menu_item_id=item.id,
                name=body.name,
                min_select=body.min_select,
                max_select=body.max_select,
                sort_order=body.sort_order,
            )
        )
        await commit_or_name_taken(self._session, "add-on group")
        return await self._result(restaurant_id, item_id)

    async def update_addon_group(
        self, restaurant_id: uuid.UUID, item_id: uuid.UUID, group_id: uuid.UUID, user: User, body: AddonGroupUpdate
    ) -> ItemOut:
        await self._item_for_write(restaurant_id, item_id, user)
        group = await self._require_group(item_id, group_id)
        changes = body.model_dump(exclude_unset=True)
        # Check the rule on the merged values: a partial update may change only one side of the range.
        if changes.get("min_select", group.min_select) > changes.get("max_select", group.max_select):
            raise InvalidAddonRuleError()
        for field, value in changes.items():
            setattr(group, field, value)
        await commit_or_name_taken(self._session, "add-on group")
        return await self._result(restaurant_id, item_id)

    async def delete_addon_group(
        self, restaurant_id: uuid.UUID, item_id: uuid.UUID, group_id: uuid.UUID, user: User
    ) -> None:
        await self._item_for_write(restaurant_id, item_id, user)
        group = await self._require_group(item_id, group_id)
        await self._session.delete(group)
        await self._session.commit()

    # ---- Add-ons --------------------------------------------------------------

    async def create_addon(
        self, restaurant_id: uuid.UUID, item_id: uuid.UUID, group_id: uuid.UUID, user: User, body: AddonCreate
    ) -> ItemOut:
        await self._item_for_write(restaurant_id, item_id, user)
        group = await self._require_group(item_id, group_id)
        self._repo.add(
            MenuItemAddon(
                addon_group_id=group.id,
                name=body.name,
                price=body.price,
                is_available=body.is_available,
                sort_order=body.sort_order,
            )
        )
        await commit_or_name_taken(self._session, "add-on")
        return await self._result(restaurant_id, item_id)

    async def update_addon(
        self,
        restaurant_id: uuid.UUID,
        item_id: uuid.UUID,
        group_id: uuid.UUID,
        addon_id: uuid.UUID,
        user: User,
        body: AddonUpdate,
    ) -> ItemOut:
        await self._item_for_write(restaurant_id, item_id, user)
        await self._require_group(item_id, group_id)
        addon = await self._require_addon(group_id, addon_id)
        for field, value in body.model_dump(exclude_unset=True).items():
            setattr(addon, field, value)
        await commit_or_name_taken(self._session, "add-on")
        return await self._result(restaurant_id, item_id)

    async def delete_addon(
        self,
        restaurant_id: uuid.UUID,
        item_id: uuid.UUID,
        group_id: uuid.UUID,
        addon_id: uuid.UUID,
        user: User,
    ) -> None:
        await self._item_for_write(restaurant_id, item_id, user)
        await self._require_group(item_id, group_id)
        addon = await self._require_addon(group_id, addon_id)
        await self._session.delete(addon)
        await self._session.commit()

    # ---- Helpers --------------------------------------------------------------

    async def _require_group(self, item_id: uuid.UUID, group_id: uuid.UUID) -> MenuItemAddonGroup:
        group = await self._repo.get_addon_group(item_id, group_id)
        if group is None:
            raise NotFoundError("Add-on group not found.")
        return group

    async def _require_addon(self, group_id: uuid.UUID, addon_id: uuid.UUID) -> MenuItemAddon:
        addon = await self._repo.get_addon(group_id, addon_id)
        if addon is None:
            raise NotFoundError("Add-on not found.")
        return addon
