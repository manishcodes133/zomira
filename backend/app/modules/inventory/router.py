import uuid

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.integrations.storage import StorageDep
from app.modules.inventory.service import InventoryService
from app.modules.menus.schemas import InventoryUpdate, ItemOut
from app.modules.users.models import User

router = APIRouter(prefix="/restaurants/{restaurant_id}/menu/items/{item_id}", tags=["inventory"])

MANAGE = Depends(require_permissions(PermissionCode.RESTAURANT_MANAGE))


@router.put("/inventory", response_model=ItemOut, summary="Set stock on hand for an item (null quantity = not tracked)")
async def set_inventory(
    restaurant_id: uuid.UUID,
    item_id: uuid.UUID,
    body: InventoryUpdate,
    session: DbSession,
    storage: StorageDep,
    user: User = MANAGE,
) -> ItemOut:
    return await InventoryService(session, storage).set_level(restaurant_id, item_id, user, body)
