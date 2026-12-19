import uuid

from sqlalchemy import CheckConstraint, Column, ForeignKey, SmallInteger, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.menus.models import MenuItem, MenuItemAddon, MenuItemVariant
from app.modules.restaurants.models import Restaurant
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin

MAX_LINE_QUANTITY = 20
MAX_LINES_PER_CART = 30

# Add-ons chosen for one cart line. Deleting an add-on from the menu removes it from the line.
cart_item_addons = Table(
    "cart_item_addons",
    Base.metadata,
    Column("cart_item_id", ForeignKey("cart_items.id", ondelete="CASCADE"), primary_key=True),
    Column("addon_id", ForeignKey("menu_item_addons.id", ondelete="CASCADE"), primary_key=True),
)


class Cart(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One active cart per customer. Every line comes from the same restaurant (restaurant_id)."""

    __tablename__ = "carts"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    restaurant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), index=True)

    restaurant: Mapped[Restaurant] = relationship(lazy="raise")
    items: Mapped[list["CartItem"]] = relationship(
        back_populates="cart",
        cascade="all, delete-orphan",
        order_by="CartItem.created_at",
        lazy="raise",
    )


class CartItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "cart_items"
    __table_args__ = (
        CheckConstraint(f"quantity BETWEEN 1 AND {MAX_LINE_QUANTITY}", name="quantity_range"),
    )

    cart_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("carts.id", ondelete="CASCADE"), index=True)
    menu_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_items.id", ondelete="CASCADE"), index=True)
    # Deleting a size from the menu removes the line, because the chosen size no longer exists.
    variant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("menu_item_variants.id", ondelete="CASCADE"), index=True
    )
    quantity: Mapped[int] = mapped_column(SmallInteger, default=1)

    cart: Mapped[Cart] = relationship(back_populates="items", lazy="raise")
    menu_item: Mapped[MenuItem] = relationship(lazy="raise")
    variant: Mapped[MenuItemVariant | None] = relationship(lazy="raise")
    addons: Mapped[list[MenuItemAddon]] = relationship(secondary=cart_item_addons, lazy="raise")
