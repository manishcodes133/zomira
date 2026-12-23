from fastapi import APIRouter, Depends

from app.api.deps import verify_csrf
from app.api.health import router as health_router
from app.modules.addresses.router import router as addresses_router
from app.modules.cart.router import router as cart_router
from app.modules.checkout.router import router as checkout_router
from app.modules.auth.router import router as auth_router
from app.modules.catalog.router import admin_router as catalog_admin_router
from app.integrations.storage.router import router as media_router
from app.modules.delivery.admin_router import router as delivery_admin_router
from app.modules.delivery.router import router as delivery_router
from app.modules.discovery.router import router as discovery_router
from app.modules.favourites.router import router as favourites_router
from app.modules.catalog.router import public_router as catalog_router
from app.modules.inventory.router import router as inventory_router
from app.modules.menus.options_router import router as menu_options_router
from app.modules.notifications.router import router as notifications_router
from app.modules.platform.router import router as platform_admin_router
from app.modules.menus.router import router as menu_router
from app.modules.orders.restaurant_router import router as restaurant_orders_router
from app.modules.orders.router import router as orders_router
from app.modules.orders.webhook_router import router as payments_webhook_router
from app.modules.restaurant_staff.router import router as staff_router
from app.modules.restaurants.admin_router import router as restaurant_admin_router
from app.modules.restaurants.router import router as restaurants_router
from app.modules.users.router import router as users_router

# Aggregates all HTTP routers. Mounted under /api in app.main.
# verify_csrf applies to every route: it only acts on state-changing requests that carry session cookies.
api_router = APIRouter(dependencies=[Depends(verify_csrf)])
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(restaurants_router)
api_router.include_router(staff_router)
api_router.include_router(restaurant_admin_router)
api_router.include_router(catalog_router)
api_router.include_router(catalog_admin_router)
api_router.include_router(menu_router)
api_router.include_router(menu_options_router)
api_router.include_router(inventory_router)
api_router.include_router(media_router)
api_router.include_router(discovery_router)
api_router.include_router(favourites_router)
api_router.include_router(addresses_router)
api_router.include_router(cart_router)
api_router.include_router(checkout_router)
api_router.include_router(orders_router)
api_router.include_router(restaurant_orders_router)
api_router.include_router(payments_webhook_router)
api_router.include_router(delivery_router)
api_router.include_router(delivery_admin_router)
api_router.include_router(notifications_router)
api_router.include_router(platform_admin_router)
