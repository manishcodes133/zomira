"""Canonical role and permission names.

The seeded values live in the Alembic migrations that create them. If you add a code here,
add it to a new migration too, otherwise no role can be granted it.
"""

from enum import StrEnum


class RoleName(StrEnum):
    CUSTOMER = "customer"
    RESTAURANT_OWNER = "restaurant_owner"
    RESTAURANT_STAFF = "restaurant_staff"
    DELIVERY_PARTNER = "delivery_partner"
    SUPER_ADMIN = "super_admin"


class PermissionCode(StrEnum):
    PROFILE_READ = "profile:read"
    PROFILE_UPDATE = "profile:update"
    ADMIN_USERS_MANAGE = "admin:users:manage"
    # Restaurants. Scope within a restaurant (owner / manager / staff) is checked by the service layer.
    RESTAURANT_CREATE = "restaurant:create"
    RESTAURANT_VIEW = "restaurant:view"
    RESTAURANT_MANAGE = "restaurant:manage"
    ADMIN_RESTAURANTS_REVIEW = "admin:restaurants:review"
    ADMIN_CATALOG_MANAGE = "admin:catalog:manage"
    # Delivery partners. Approval state (pending, approved, suspended) is checked by the delivery service too.
    DELIVERY_WORK = "delivery:work"
    ADMIN_DELIVERY_PARTNERS_REVIEW = "admin:delivery_partners:review"
    # Platform administration (Phase 11). Each area has its own code so a grant can be narrower than super admin.
    ADMIN_DASHBOARD_VIEW = "admin:dashboard:view"
    ADMIN_ORDERS_VIEW = "admin:orders:view"
    ADMIN_PAYMENTS_VIEW = "admin:payments:view"
    ADMIN_COUPONS_MANAGE = "admin:coupons:manage"
    ADMIN_COMMISSIONS_MANAGE = "admin:commissions:manage"
    ADMIN_AUDIT_VIEW = "admin:audit:view"
