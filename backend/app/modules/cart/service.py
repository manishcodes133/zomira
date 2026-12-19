import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.integrations.storage.base import ObjectStorage
from app.modules.cart.errors import (
    CartFullError,
    CartRestaurantConflictError,
    ItemUnavailableError,
    QuantityLimitError,
)
from app.modules.cart.evaluation import CartEvaluation, evaluate_cart
from app.modules.cart.models import MAX_LINES_PER_CART, MAX_LINE_QUANTITY, Cart, CartItem
from app.modules.cart.repository import CartRepository
from app.modules.cart.schemas import CartItemIn, CartOut, cart_out
from app.modules.cart.selection import validate_selection
from app.modules.discovery.repository import DiscoveryRepository
from app.modules.inventory.rules import is_in_stock
from app.modules.menus.repository import MenuRepository
from app.modules.users.models import User


class CartService:
    """The signed-in customer's single cart. Every mutation runs in one transaction with the cart row locked."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = CartRepository(session)
        self._menus = MenuRepository(session)
        self._discovery = DiscoveryRepository(session)

    async def evaluation(self, user: User, now: datetime) -> CartEvaluation:
        cart = await self._repo.load_for_user(user.id)
        inventory = await self._menus.inventory_for_restaurant(cart.restaurant_id) if cart is not None else {}
        return evaluate_cart(cart, inventory, now)

    async def view(self, user: User, now: datetime) -> CartOut:
        return cart_out(await self.evaluation(user, now), now)

    async def add_item(self, user: User, body: CartItemIn, now: datetime) -> CartOut:
        item = await self._repo.menu_item(body.menu_item_id)
        # A dish from a restaurant visitors cannot see looks the same as a dish that does not exist.
        if item is None or await self._discovery.public_by_id(item.restaurant_id) is None:
            raise NotFoundError("Menu item not found.")

        inventory = await self._menus.get_inventory(item.id)
        if not item.is_available:
            raise ItemUnavailableError("This dish is switched off right now.")
        if not is_in_stock(inventory.quantity if inventory else None):
            raise ItemUnavailableError("This dish is sold out.")

        variant, addons = validate_selection(item, body.variant_id, body.addon_ids)
        addon_ids = {addon.id for addon in addons}

        await self._repo.ensure_row(user.id, item.restaurant_id)
        cart = await self._repo.load_for_user(user.id, lock=True)
        if cart is None:  # pragma: no cover - the row was just ensured and is locked
            raise NotFoundError("Cart not found.")

        if cart.restaurant_id != item.restaurant_id:
            if cart.items:
                raise CartRestaurantConflictError(await self._repo.restaurant_name(cart.restaurant_id))
            cart.restaurant_id = item.restaurant_id

        existing = next(
            (
                line
                for line in cart.items
                if line.menu_item_id == item.id
                and line.variant_id == (variant.id if variant else None)
                and {addon.id for addon in line.addons} == addon_ids
            ),
            None,
        )
        if existing is not None:
            new_quantity = existing.quantity + body.quantity
            if new_quantity > MAX_LINE_QUANTITY:
                raise QuantityLimitError(MAX_LINE_QUANTITY)
            existing.quantity = new_quantity
        else:
            if len(cart.items) >= MAX_LINES_PER_CART:
                raise CartFullError(MAX_LINES_PER_CART)
            line = CartItem(
                cart_id=cart.id,
                menu_item_id=item.id,
                variant_id=variant.id if variant else None,
                quantity=body.quantity,
            )
            line.addons = addons
            self._session.add(line)

        await self._session.commit()
        return await self.view(user, now)

    async def update_quantity(self, user: User, line_id: uuid.UUID, quantity: int, now: datetime) -> CartOut:
        cart = await self._require_locked_cart(user)
        line = self._find_line(cart, line_id)
        line.quantity = quantity
        await self._session.commit()
        return await self.view(user, now)

    async def remove_line(self, user: User, line_id: uuid.UUID, now: datetime) -> CartOut:
        cart = await self._require_locked_cart(user)
        line = self._find_line(cart, line_id)
        await self._session.delete(line)
        await self._session.commit()
        return await self.view(user, now)

    async def clear(self, user: User) -> None:
        cart = await self._repo.load_for_user(user.id)
        if cart is not None:
            await self._repo.delete_cart(cart.id)
            await self._session.commit()

    async def _require_locked_cart(self, user: User) -> Cart:
        cart = await self._repo.load_for_user(user.id, lock=True)
        if cart is None:
            raise NotFoundError("Cart item not found.")
        return cart

    @staticmethod
    def _find_line(cart: Cart, line_id: uuid.UUID) -> CartItem:
        line = next((candidate for candidate in cart.items if candidate.id == line_id), None)
        if line is None:
            raise NotFoundError("Cart item not found.")
        return line
