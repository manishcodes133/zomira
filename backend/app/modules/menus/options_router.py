import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.integrations.storage import StorageDep
from app.modules.menus.options_service import MenuOptionsService
from app.modules.menus.schemas import (
    AddonCreate,
    AddonGroupCreate,
    AddonGroupUpdate,
    AddonUpdate,
    ItemOut,
    VariantCreate,
    VariantUpdate,
)
from app.modules.users.models import User

router = APIRouter(prefix="/restaurants/{restaurant_id}/menu/items/{item_id}", tags=["menu"])

MANAGE = Depends(require_permissions(PermissionCode.RESTAURANT_MANAGE))


# ---- Variants ---------------------------------------------------------------


@router.post("/variants", status_code=status.HTTP_201_CREATED, response_model=ItemOut, summary="Add a variant")
async def create_variant(
    restaurant_id: uuid.UUID, item_id: uuid.UUID, body: VariantCreate, session: DbSession, storage: StorageDep,
    user: User = MANAGE,
) -> ItemOut:
    return await MenuOptionsService(session, storage).create_variant(restaurant_id, item_id, user, body)


@router.patch("/variants/{variant_id}", response_model=ItemOut, summary="Update a variant")
async def update_variant(
    restaurant_id: uuid.UUID, item_id: uuid.UUID, variant_id: uuid.UUID, body: VariantUpdate,
    session: DbSession, storage: StorageDep, user: User = MANAGE,
) -> ItemOut:
    return await MenuOptionsService(session, storage).update_variant(restaurant_id, item_id, variant_id, user, body)


@router.delete("/variants/{variant_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a variant")
async def delete_variant(
    restaurant_id: uuid.UUID, item_id: uuid.UUID, variant_id: uuid.UUID, session: DbSession, storage: StorageDep,
    user: User = MANAGE,
) -> None:
    await MenuOptionsService(session, storage).delete_variant(restaurant_id, item_id, variant_id, user)


# ---- Add-on groups ----------------------------------------------------------


@router.post(
    "/addon-groups",
    status_code=status.HTTP_201_CREATED,
    response_model=ItemOut,
    summary="Add an add-on group (min_select 0 = optional, 1 or more = required)",
)
async def create_addon_group(
    restaurant_id: uuid.UUID, item_id: uuid.UUID, body: AddonGroupCreate, session: DbSession, storage: StorageDep,
    user: User = MANAGE,
) -> ItemOut:
    return await MenuOptionsService(session, storage).create_addon_group(restaurant_id, item_id, user, body)


@router.patch("/addon-groups/{group_id}", response_model=ItemOut, summary="Update an add-on group")
async def update_addon_group(
    restaurant_id: uuid.UUID, item_id: uuid.UUID, group_id: uuid.UUID, body: AddonGroupUpdate,
    session: DbSession, storage: StorageDep, user: User = MANAGE,
) -> ItemOut:
    return await MenuOptionsService(session, storage).update_addon_group(restaurant_id, item_id, group_id, user, body)


@router.delete("/addon-groups/{group_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an add-on group")
async def delete_addon_group(
    restaurant_id: uuid.UUID, item_id: uuid.UUID, group_id: uuid.UUID, session: DbSession, storage: StorageDep,
    user: User = MANAGE,
) -> None:
    await MenuOptionsService(session, storage).delete_addon_group(restaurant_id, item_id, group_id, user)


# ---- Add-ons ----------------------------------------------------------------


@router.post(
    "/addon-groups/{group_id}/addons",
    status_code=status.HTTP_201_CREATED,
    response_model=ItemOut,
    summary="Add an add-on to a group",
)
async def create_addon(
    restaurant_id: uuid.UUID, item_id: uuid.UUID, group_id: uuid.UUID, body: AddonCreate,
    session: DbSession, storage: StorageDep, user: User = MANAGE,
) -> ItemOut:
    return await MenuOptionsService(session, storage).create_addon(restaurant_id, item_id, group_id, user, body)


@router.patch("/addon-groups/{group_id}/addons/{addon_id}", response_model=ItemOut, summary="Update an add-on")
async def update_addon(
    restaurant_id: uuid.UUID, item_id: uuid.UUID, group_id: uuid.UUID, addon_id: uuid.UUID, body: AddonUpdate,
    session: DbSession, storage: StorageDep, user: User = MANAGE,
) -> ItemOut:
    return await MenuOptionsService(session, storage).update_addon(
        restaurant_id, item_id, group_id, addon_id, user, body
    )


@router.delete(
    "/addon-groups/{group_id}/addons/{addon_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an add-on",
)
async def delete_addon(
    restaurant_id: uuid.UUID, item_id: uuid.UUID, group_id: uuid.UUID, addon_id: uuid.UUID,
    session: DbSession, storage: StorageDep, user: User = MANAGE,
) -> None:
    await MenuOptionsService(session, storage).delete_addon(restaurant_id, item_id, group_id, addon_id, user)
