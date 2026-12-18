import uuid
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin

FOOD_TYPES = ("veg", "non_veg", "egg")
_FOOD_TYPE_VALUES = ", ".join(f"'{value}'" for value in FOOD_TYPES)


class FoodCategory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A restaurant's own menu section, such as 'Starters'. Separate from the platform-wide restaurant categories."""

    __tablename__ = "food_categories"
    __table_args__ = (UniqueConstraint("restaurant_id", "name"),)

    restaurant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    items: Mapped[list["MenuItem"]] = relationship(back_populates="food_category", lazy="raise")


class MenuItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "menu_items"
    __table_args__ = (
        CheckConstraint(f"food_type IN ({_FOOD_TYPE_VALUES})", name="food_type_valid"),
        CheckConstraint("base_price > 0", name="base_price_positive"),
    )

    restaurant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), index=True)
    # RESTRICT: a category cannot be deleted while it still holds items.
    food_category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("food_categories.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    food_type: Mapped[str] = mapped_column(String(10), default="veg")
    base_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    # Storage key of the image (for example "menu/<restaurant>/<item>/<uuid>.jpg"). The URL is derived at read time.
    image_key: Mapped[str | None] = mapped_column(String(255))
    # Manual 86 switch. Stock levels are checked separately (see inventory).
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    food_category: Mapped[FoodCategory] = relationship(back_populates="items", lazy="raise")
    variants: Mapped[list["MenuItemVariant"]] = relationship(
        back_populates="menu_item",
        cascade="all, delete-orphan",
        order_by="MenuItemVariant.sort_order",
        lazy="raise",
    )
    addon_groups: Mapped[list["MenuItemAddonGroup"]] = relationship(
        back_populates="menu_item",
        cascade="all, delete-orphan",
        order_by="MenuItemAddonGroup.sort_order",
        lazy="raise",
    )


class MenuItemVariant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A size or portion option. price_delta is added to the item's base price."""

    __tablename__ = "menu_item_variants"
    __table_args__ = (
        UniqueConstraint("menu_item_id", "name"),
        CheckConstraint("price_delta >= 0", name="price_delta_non_negative"),
    )

    menu_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_items.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    price_delta: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    menu_item: Mapped[MenuItem] = relationship(back_populates="variants", lazy="raise")


class MenuItemAddonGroup(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A set of add-ons with selection rules. min_select >= 1 makes the group mandatory."""

    __tablename__ = "menu_item_addon_groups"
    __table_args__ = (
        UniqueConstraint("menu_item_id", "name"),
        CheckConstraint("min_select >= 0", name="min_select_non_negative"),
        CheckConstraint("max_select >= 1", name="max_select_positive"),
        CheckConstraint("min_select <= max_select", name="select_range"),
    )

    menu_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_items.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    min_select: Mapped[int] = mapped_column(Integer, default=0)
    max_select: Mapped[int] = mapped_column(Integer, default=1)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    menu_item: Mapped[MenuItem] = relationship(back_populates="addon_groups", lazy="raise")
    addons: Mapped[list["MenuItemAddon"]] = relationship(
        back_populates="addon_group",
        cascade="all, delete-orphan",
        order_by="MenuItemAddon.sort_order",
        lazy="raise",
    )


class MenuItemAddon(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "menu_item_addons"
    __table_args__ = (
        UniqueConstraint("addon_group_id", "name"),
        CheckConstraint("price >= 0", name="price_non_negative"),
    )

    addon_group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("menu_item_addon_groups.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(60))
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    addon_group: Mapped[MenuItemAddonGroup] = relationship(back_populates="addons", lazy="raise")
