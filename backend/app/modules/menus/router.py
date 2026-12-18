import uuid

from fastapi import APIRouter, Depends, File, UploadFile, status

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.integrations.storage import StorageDep
from app.modules.menus.schemas import CategoryCreate, CategoryOut, CategoryUpdate, ItemCreate, ItemOut, ItemUpdate, MenuOut
from app.modules.menus.service import MenuService
from app.modules.users.models import User
from app.shared.images import MAX_IMAGE_BYTES

router = APIRouter(prefix="/restaurants/{restaurant_id}/menu", tags=["menu"])

VIEW = Depends(require_permissions(PermissionCode.RESTAURANT_VIEW))
MANAGE = Depends(require_permissions(PermissionCode.RESTAURANT_MANAGE))


@router.get("", response_model=MenuOut, summary="Full menu: categories, items, options and stock")
async def get_menu(restaurant_id: uuid.UUID, session: DbSession, storage: StorageDep, user: User = VIEW) -> MenuOut:
    return await MenuService(session, storage).tree(restaurant_id, user)


# ---- Categories -------------------------------------------------------------


@router.post("/categories", status_code=status.HTTP_201_CREATED, response_model=CategoryOut, summary="Add a menu category")
async def create_category(
    restaurant_id: uuid.UUID, body: CategoryCreate, session: DbSession, storage: StorageDep, user: User = MANAGE
) -> CategoryOut:
    return await MenuService(session, storage).create_category(restaurant_id, user, body)


@router.patch("/categories/{category_id}", response_model=CategoryOut, summary="Rename or reorder a category")
async def update_category(
    restaurant_id: uuid.UUID,
    category_id: uuid.UUID,
    body: CategoryUpdate,
    session: DbSession,
    storage: StorageDep,
    user: User = MANAGE,
) -> CategoryOut:
    return await MenuService(session, storage).update_category(restaurant_id, category_id, user, body)


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an empty category",
)
async def delete_category(
    restaurant_id: uuid.UUID, category_id: uuid.UUID, session: DbSession, storage: StorageDep, user: User = MANAGE
) -> None:
    await MenuService(session, storage).delete_category(restaurant_id, category_id, user)


# ---- Items ------------------------------------------------------------------


@router.post("/items", status_code=status.HTTP_201_CREATED, response_model=ItemOut, summary="Add a menu item")
async def create_item(
    restaurant_id: uuid.UUID, body: ItemCreate, session: DbSession, storage: StorageDep, user: User = MANAGE
) -> ItemOut:
    return await MenuService(session, storage).create_item(restaurant_id, user, body)


@router.patch("/items/{item_id}", response_model=ItemOut, summary="Update a menu item, including the availability switch")
async def update_item(
    restaurant_id: uuid.UUID,
    item_id: uuid.UUID,
    body: ItemUpdate,
    session: DbSession,
    storage: StorageDep,
    user: User = MANAGE,
) -> ItemOut:
    return await MenuService(session, storage).update_item(restaurant_id, item_id, user, body)


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a menu item")
async def delete_item(
    restaurant_id: uuid.UUID, item_id: uuid.UUID, session: DbSession, storage: StorageDep, user: User = MANAGE
) -> None:
    await MenuService(session, storage).delete_item(restaurant_id, item_id, user)


@router.put("/items/{item_id}/image", response_model=ItemOut, summary="Upload or replace an item image")
async def upload_item_image(
    restaurant_id: uuid.UUID,
    item_id: uuid.UUID,
    session: DbSession,
    storage: StorageDep,
    file: UploadFile = File(..., description="JPEG, PNG or WebP, up to 5 MB"),
    user: User = MANAGE,
) -> ItemOut:
    # Read one byte past the limit: enough to detect an oversized upload without buffering all of it.
    data = await file.read(MAX_IMAGE_BYTES + 1)
    return await MenuService(session, storage).set_image(restaurant_id, item_id, user, data)


@router.delete("/items/{item_id}/image", response_model=ItemOut, summary="Remove an item image")
async def remove_item_image(
    restaurant_id: uuid.UUID, item_id: uuid.UUID, session: DbSession, storage: StorageDep, user: User = MANAGE
) -> ItemOut:
    return await MenuService(session, storage).remove_image(restaurant_id, item_id, user)
