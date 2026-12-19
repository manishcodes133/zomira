import uuid

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.addresses.schemas import AddressIn, AddressOut, AddressPatch
from app.modules.addresses.service import AddressService
from app.modules.users.models import User

router = APIRouter(prefix="/addresses", tags=["addresses"])

READER = Depends(require_permissions(PermissionCode.PROFILE_READ))
WRITER = Depends(require_permissions(PermissionCode.PROFILE_UPDATE))


@router.get("", response_model=list[AddressOut], summary="Your saved delivery addresses")
async def list_addresses(session: DbSession, user: User = READER) -> list[AddressOut]:
    return await AddressService(session).list(user)


@router.post("", response_model=AddressOut, status_code=status.HTTP_201_CREATED, summary="Save an address")
async def create_address(body: AddressIn, session: DbSession, user: User = WRITER) -> AddressOut:
    return await AddressService(session).create(user, body)


@router.patch("/{address_id}", response_model=AddressOut, summary="Edit an address or make it the default")
async def update_address(
    address_id: uuid.UUID, body: AddressPatch, session: DbSession, user: User = WRITER
) -> AddressOut:
    return await AddressService(session).update(user, address_id, body)


@router.delete("/{address_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an address")
async def delete_address(address_id: uuid.UUID, session: DbSession, user: User = WRITER) -> Response:
    await AddressService(session).delete(user, address_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
