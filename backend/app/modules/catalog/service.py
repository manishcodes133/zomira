import uuid
from typing import Literal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.admin.service import record_audit
from app.modules.catalog.models import Cuisine, RestaurantCategory
from app.modules.catalog.schemas import CatalogCreate, CatalogUpdate
from app.modules.users.models import User
from app.shared.slugs import slugify

CatalogModel = RestaurantCategory | Cuisine
CatalogKind = Literal["category", "cuisine"]


def _model(kind: CatalogKind) -> type[RestaurantCategory] | type[Cuisine]:
    return RestaurantCategory if kind == "category" else Cuisine


class CatalogService:
    """Admin management of categories and cuisines. Both are reference data used by restaurant profiles."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_items(self, kind: CatalogKind, *, active_only: bool) -> list[CatalogModel]:
        model = _model(kind)
        query = select(model).order_by(model.name)
        if active_only:
            query = query.where(model.is_active.is_(True))
        result = await self._session.execute(query)
        return list(result.scalars().all())

    async def get_active_by_ids(self, kind: CatalogKind, ids: list[uuid.UUID]) -> list[CatalogModel]:
        model = _model(kind)
        result = await self._session.execute(select(model).where(model.id.in_(ids), model.is_active.is_(True)))
        return list(result.scalars().all())

    async def create(self, kind: CatalogKind, data: CatalogCreate, actor: User) -> CatalogModel:
        model = _model(kind)
        item = model(name=data.name, slug=slugify(data.name), is_active=True)
        self._session.add(item)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise ConflictError(f"A {kind} with this name already exists.", code="catalog_name_taken") from exc
        record_audit(self._session, actor.id, f"{kind}.create", kind, item.id, {"name": data.name})
        await self._session.commit()
        return item

    async def update(self, kind: CatalogKind, item_id: uuid.UUID, data: CatalogUpdate, actor: User) -> CatalogModel:
        model = _model(kind)
        item = await self._session.get(model, item_id)
        if item is None:
            raise NotFoundError(f"{kind.capitalize()} not found.")
        changes = data.model_dump(exclude_unset=True)
        if changes.get("name") is not None:
            item.name = changes["name"]
            item.slug = slugify(changes["name"])
        if changes.get("is_active") is not None:
            item.is_active = changes["is_active"]
        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise ConflictError(f"A {kind} with this name already exists.", code="catalog_name_taken") from exc
        record_audit(self._session, actor.id, f"{kind}.update", kind, item.id, changes)
        await self._session.commit()
        return item
