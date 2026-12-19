from datetime import datetime

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.checkout.schemas import QuoteIn, QuoteOut
from app.modules.checkout.service import CheckoutService
from app.modules.users.models import User
from app.shared.clock import Now

router = APIRouter(prefix="/checkout", tags=["checkout"])

CUSTOMER = Depends(require_permissions(PermissionCode.PROFILE_READ))


@router.post("/quote", response_model=QuoteOut, summary="Price the cart for a delivery address (nothing is saved)")
async def quote(body: QuoteIn, session: DbSession, user: User = CUSTOMER, now: datetime = Now) -> QuoteOut:
    return await CheckoutService(session).quote(user, body, now)
