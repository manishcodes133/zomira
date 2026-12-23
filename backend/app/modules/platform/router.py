"""Platform administration routes under /api/admin. Each route names the permission it needs.

Super admins hold every permission. Narrower grants can be made per area, so the server, not the menu, decides.
"""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import DbSession, require_permissions
from app.core.permissions import PermissionCode
from app.modules.platform.schemas import (
    AuditOut,
    CommissionIn,
    CommissionRowOut,
    CouponAdminOut,
    CouponIn,
    CouponPatchIn,
    DashboardOut,
    OrderMonitorOut,
    PaymentMonitorOut,
    RefundMonitorOut,
    SettingsIn,
    SettingsOut,
    UserAdminOut,
    UserSuspendIn,
)
from app.modules.platform.service import (
    CommissionService,
    CouponAdminService,
    DashboardService,
    MonitorService,
    UserAdminService,
)
from app.modules.users.models import User
from app.realtime.outbox import commit_and_publish
from app.shared.clock import Now
from app.shared.pagination import Page, PageParams

router = APIRouter(prefix="/admin", tags=["admin: platform"])

DASHBOARD = Depends(require_permissions(PermissionCode.ADMIN_DASHBOARD_VIEW))
USERS = Depends(require_permissions(PermissionCode.ADMIN_USERS_MANAGE))
COUPONS = Depends(require_permissions(PermissionCode.ADMIN_COUPONS_MANAGE))
COMMISSIONS = Depends(require_permissions(PermissionCode.ADMIN_COMMISSIONS_MANAGE))
ORDERS = Depends(require_permissions(PermissionCode.ADMIN_ORDERS_VIEW))
PAYMENTS = Depends(require_permissions(PermissionCode.ADMIN_PAYMENTS_VIEW))
AUDIT = Depends(require_permissions(PermissionCode.ADMIN_AUDIT_VIEW))

OrderStatusFilter = Literal[
    "pending_payment", "placed", "confirmed", "preparing", "ready_for_pickup", "picked_up",
    "out_for_delivery", "delivered", "payment_failed", "cancelled", "rejected", "refund_pending", "refunded",
]


@router.get("/dashboard", response_model=DashboardOut, summary="Platform figures for a window of days")
async def dashboard(
    session: DbSession,
    days: int = Query(default=7, ge=1, le=90),
    _: User = DASHBOARD,
    now: datetime = Now,
) -> DashboardOut:
    return await DashboardService(session).summary(days, now)


# Users

@router.get("/users", response_model=Page[UserAdminOut], summary="Search customer and partner accounts")
async def list_users(
    session: DbSession,
    page: PageParams = Depends(),
    q: str | None = Query(default=None, max_length=100),
    role: str | None = Query(default=None, max_length=40),
    _: User = USERS,
) -> Page[UserAdminOut]:
    users, total = await UserAdminService(session).list(query=q, role=role, limit=page.limit, offset=page.offset)
    items = [UserAdminOut(id=u.id, email=u.email, full_name=u.full_name, phone=u.phone, is_active=u.is_active, roles=sorted(r.name for r in u.roles), created_at=u.created_at) for u in users]
    return Page[UserAdminOut](items=items, total=total, limit=page.limit, offset=page.offset)


@router.post("/users/{user_id}/suspend", response_model=UserAdminOut, summary="Suspend an account and end its sessions")
async def suspend_user(user_id: uuid.UUID, body: UserSuspendIn, session: DbSession, admin: User = USERS, now: datetime = Now) -> UserAdminOut:
    user = await UserAdminService(session).suspend(admin, user_id, body.reason, now)
    await commit_and_publish(session)
    return UserAdminOut(id=user.id, email=user.email, full_name=user.full_name, phone=user.phone, is_active=user.is_active, roles=sorted(r.name for r in user.roles), created_at=user.created_at)


@router.post("/users/{user_id}/reactivate", response_model=UserAdminOut, summary="Lift a suspension")
async def reactivate_user(user_id: uuid.UUID, session: DbSession, admin: User = USERS) -> UserAdminOut:
    user = await UserAdminService(session).reactivate(admin, user_id)
    await commit_and_publish(session)
    return UserAdminOut(id=user.id, email=user.email, full_name=user.full_name, phone=user.phone, is_active=user.is_active, roles=sorted(r.name for r in user.roles), created_at=user.created_at)


# Coupons

@router.get("/coupons", response_model=Page[CouponAdminOut], summary="All coupons, newest first")
async def list_coupons(
    session: DbSession,
    page: PageParams = Depends(),
    active: bool | None = Query(default=None),
    _: User = COUPONS,
) -> Page[CouponAdminOut]:
    coupons, total = await CouponAdminService(session).list(active=active, limit=page.limit, offset=page.offset)
    return Page[CouponAdminOut](items=[CouponAdminOut.model_validate(c, from_attributes=True) for c in coupons], total=total, limit=page.limit, offset=page.offset)


@router.post("/coupons", response_model=CouponAdminOut, status_code=status.HTTP_201_CREATED, summary="Create a platform-wide or restaurant coupon")
async def create_coupon(body: CouponIn, session: DbSession, admin: User = COUPONS) -> CouponAdminOut:
    coupon = await CouponAdminService(session).create(admin, body)
    await commit_and_publish(session)
    return CouponAdminOut.model_validate(coupon, from_attributes=True)


@router.patch("/coupons/{coupon_id}", response_model=CouponAdminOut, summary="Pause, extend or limit a coupon")
async def update_coupon(coupon_id: uuid.UUID, body: CouponPatchIn, session: DbSession, admin: User = COUPONS) -> CouponAdminOut:
    coupon = await CouponAdminService(session).update(admin, coupon_id, body)
    await commit_and_publish(session)
    return CouponAdminOut.model_validate(coupon, from_attributes=True)


# Commissions and settings

@router.get("/settings", response_model=SettingsOut, summary="Platform settings")
async def get_settings_(session: DbSession, _: User = COMMISSIONS) -> SettingsOut:
    return SettingsOut(default_commission_percent=await CommissionService(session).settings())


@router.put("/settings", response_model=SettingsOut, summary="Change the default commission")
async def put_settings(body: SettingsIn, session: DbSession, admin: User = COMMISSIONS, now: datetime = Now) -> SettingsOut:
    percent = await CommissionService(session).set_default(admin, body.default_commission_percent, now)
    await commit_and_publish(session)
    return SettingsOut(default_commission_percent=percent)


@router.get("/commissions", response_model=Page[CommissionRowOut], summary="Commission per restaurant")
async def list_commissions(
    session: DbSession, page: PageParams = Depends(), _: User = COMMISSIONS
) -> Page[CommissionRowOut]:
    service = CommissionService(session)
    default = await service.settings()
    rows, total = await service.list(limit=page.limit, offset=page.offset)
    items = [
        CommissionRowOut(
            restaurant_id=restaurant.id, name=restaurant.name, status=restaurant.status,
            percent=percent, effective_percent=percent if percent is not None else default,
        )
        for restaurant, percent in rows
    ]
    return Page[CommissionRowOut](items=items, total=total, limit=page.limit, offset=page.offset)


@router.put("/restaurants/{restaurant_id}/commission", status_code=status.HTTP_204_NO_CONTENT, summary="Set or clear a restaurant's commission")
async def put_commission(restaurant_id: uuid.UUID, body: CommissionIn, session: DbSession, admin: User = COMMISSIONS, now: datetime = Now) -> Response:
    await CommissionService(session).set_for_restaurant(admin, restaurant_id, body.percent, now)
    await commit_and_publish(session)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Monitoring

@router.get("/orders", response_model=list[OrderMonitorOut], summary="All orders across restaurants")
async def list_orders(
    session: DbSession,
    status_filter: OrderStatusFilter | None = Query(default=None, alias="status"),
    restaurant_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0, le=10_000),
    _: User = ORDERS,
) -> list[OrderMonitorOut]:
    orders = await MonitorService(session).orders(status=status_filter, restaurant_id=restaurant_id, limit=limit, offset=offset)
    return [OrderMonitorOut.model_validate(o, from_attributes=True) for o in orders]


@router.get("/payments", response_model=list[PaymentMonitorOut], summary="Payment attempts")
async def list_payments(
    session: DbSession,
    status_filter: str | None = Query(default=None, alias="status", max_length=20),
    limit: int = Query(default=50, ge=1, le=200),
    _: User = PAYMENTS,
) -> list[PaymentMonitorOut]:
    rows = await MonitorService(session).payments(status=status_filter, limit=limit)
    return [
        PaymentMonitorOut(
            id=p.id, order_number=number, provider=p.provider, provider_order_id=p.provider_order_id,
            provider_payment_id=p.provider_payment_id, amount=p.amount, status=p.status,
            failure_reason=p.failure_reason, created_at=p.created_at,
        )
        for p, number in rows
    ]


@router.get("/refunds", response_model=list[RefundMonitorOut], summary="Refund requests and their outcome")
async def list_refunds(
    session: DbSession,
    status_filter: str | None = Query(default=None, alias="status", max_length=20),
    limit: int = Query(default=50, ge=1, le=200),
    _: User = PAYMENTS,
) -> list[RefundMonitorOut]:
    rows = await MonitorService(session).refunds(status=status_filter, limit=limit)
    return [
        RefundMonitorOut(
            id=r.id, order_number=number, provider_refund_id=r.provider_refund_id, amount=r.amount,
            status=r.status, reason=r.reason, failure_reason=r.failure_reason, created_at=r.created_at,
        )
        for r, number in rows
    ]


@router.get("/audit-logs", response_model=Page[AuditOut], summary="Administrative actions, newest first")
async def list_audit(
    session: DbSession,
    page: PageParams = Depends(),
    entity_type: str | None = Query(default=None, max_length=50),
    actor_user_id: uuid.UUID | None = Query(default=None),
    _: User = AUDIT,
) -> Page[AuditOut]:
    rows, total = await MonitorService(session).audit(entity_type=entity_type, actor_user_id=actor_user_id, limit=page.limit, offset=page.offset)
    items = [
        AuditOut(id=log.id, actor_email=email, action=log.action, entity_type=log.entity_type, entity_id=log.entity_id, details=log.details, created_at=log.created_at)
        for log, email in rows
    ]
    return Page[AuditOut](items=items, total=total, limit=page.limit, offset=page.offset)
