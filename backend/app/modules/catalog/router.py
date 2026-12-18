import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.catalog.schemas import CatalogCreate, CatalogItem, CatalogUpdate
from app.modules.catalog.service import CatalogService
from app.modules.users.models import User

public_router = APIRouter(prefix="/catalog", tags=["catalog"])
admin_router = APIRouter(prefix="/admin/catalog", tags=["admin: catalog"])

ADMIN = Depends(require_permissions(PermissionCode.ADMIN_CATALOG_MANAGE))


@public_router.get("/categories", response_model=list[CatalogItem], summary="Active restaurant categories")
async def list_categories(
    session: DbSession,
    _: User = Depends(require_permissions(PermissionCode.PROFILE_READ)),
) -> list[CatalogItem]:
    items = await CatalogService(session).list_items("category", active_only=True)
    return [CatalogItem.model_validate(item) for item in items]


@public_router.get("/cuisines", response_model=list[CatalogItem], summary="Active cuisines")
async def list_cuisines(
    session: DbSession,
    _: User = Depends(require_permissions(PermissionCode.PROFILE_READ)),
) -> list[CatalogItem]:
    items = await CatalogService(session).list_items("cuisine", active_only=True)
    return [CatalogItem.model_validate(item) for item in items]


# ---- Platform administration ----------------------------------------------------------------------

@admin_router.get("/categories", response_model=list[CatalogItem], summary="All categories, including inactive")
async def admin_list_categories(session: DbSession, _: User = ADMIN) -> list[CatalogItem]:
    items = await CatalogService(session).list_items("category", active_only=False)
    return [CatalogItem.model_validate(item) for item in items]


@admin_router.post("/categories", status_code=status.HTTP_201_CREATED, response_model=CatalogItem)
async def admin_create_category(body: CatalogCreate, session: DbSession, admin: User = ADMIN) -> CatalogItem:
    item = await CatalogService(session).create("category", body, admin)
    return CatalogItem.model_validate(item)


@admin_router.patch("/categories/{item_id}", response_model=CatalogItem)
async def admin_update_category(
    item_id: uuid.UUID, body: CatalogUpdate, session: DbSession, admin: User = ADMIN
) -> CatalogItem:
    item = await CatalogService(session).update("category", item_id, body, admin)
    return CatalogItem.model_validate(item)


@admin_router.get("/cuisines", response_model=list[CatalogItem], summary="All cuisines, including inactive")
async def admin_list_cuisines(session: DbSession, _: User = ADMIN) -> list[CatalogItem]:
    items = await CatalogService(session).list_items("cuisine", active_only=False)
    return [CatalogItem.model_validate(item) for item in items]


@admin_router.post("/cuisines", status_code=status.HTTP_201_CREATED, response_model=CatalogItem)
async def admin_create_cuisine(body: CatalogCreate, session: DbSession, admin: User = ADMIN) -> CatalogItem:
    item = await CatalogService(session).create("cuisine", body, admin)
    return CatalogItem.model_validate(item)


@admin_router.patch("/cuisines/{item_id}", response_model=CatalogItem)
async def admin_update_cuisine(
    item_id: uuid.UUID, body: CatalogUpdate, session: DbSession, admin: User = ADMIN
) -> CatalogItem:
    item = await CatalogService(session).update("cuisine", item_id, body, admin)
    return CatalogItem.model_validate(item)
