import uuid
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.integrations.storage.base import ObjectStorage
from app.modules.inventory.models import InventoryLevel
from app.modules.inventory.rules import is_in_stock
from app.modules.menus.models import FoodCategory, MenuItem, MenuItemAddonGroup, MenuItemVariant

FoodType = Literal["veg", "non_veg", "egg"]
Money = Decimal  # validated per field with max_digits / decimal_places


def _reject_nulls(data: dict, fields: tuple[str, ...]) -> None:
    """Partial updates may omit a field but may not clear a required one."""
    for field in fields:
        if field in data and data[field] is None:
            raise ValueError(f"{field} cannot be null.")


# ---- Inputs -------------------------------------------------------------------


class CategoryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=2, max_length=60)
    sort_order: int = Field(default=0, ge=0, le=1000)


class CategoryUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=60)
    sort_order: int | None = Field(default=None, ge=0, le=1000)

    @model_validator(mode="before")
    @classmethod
    def _required(cls, data: object) -> object:
        if isinstance(data, dict):
            _reject_nulls(data, ("name", "sort_order"))
        return data


class ItemCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    food_category_id: uuid.UUID
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    food_type: FoodType = "veg"
    base_price: Money = Field(gt=0, le=10000, max_digits=10, decimal_places=2)
    is_available: bool = True
    sort_order: int = Field(default=0, ge=0, le=1000)


class ItemUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    food_category_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    food_type: FoodType | None = None
    base_price: Money | None = Field(default=None, gt=0, le=10000, max_digits=10, decimal_places=2)
    is_available: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=1000)

    @model_validator(mode="before")
    @classmethod
    def _required(cls, data: object) -> object:
        if isinstance(data, dict):
            _reject_nulls(data, ("food_category_id", "name", "food_type", "base_price", "is_available", "sort_order"))
        return data


class VariantCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1, max_length=60)
    price_delta: Money = Field(default=Decimal("0"), ge=0, le=5000, max_digits=10, decimal_places=2)
    is_available: bool = True
    sort_order: int = Field(default=0, ge=0, le=1000)


class VariantUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=60)
    price_delta: Money | None = Field(default=None, ge=0, le=5000, max_digits=10, decimal_places=2)
    is_available: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=1000)

    @model_validator(mode="before")
    @classmethod
    def _required(cls, data: object) -> object:
        if isinstance(data, dict):
            _reject_nulls(data, ("name", "price_delta", "is_available", "sort_order"))
        return data


class AddonGroupCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=2, max_length=60)
    min_select: int = Field(default=0, ge=0, le=20)
    max_select: int = Field(default=1, ge=1, le=20)
    sort_order: int = Field(default=0, ge=0, le=1000)


class AddonGroupUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=60)
    min_select: int | None = Field(default=None, ge=0, le=20)
    max_select: int | None = Field(default=None, ge=1, le=20)
    sort_order: int | None = Field(default=None, ge=0, le=1000)

    @model_validator(mode="before")
    @classmethod
    def _required(cls, data: object) -> object:
        if isinstance(data, dict):
            _reject_nulls(data, ("name", "min_select", "max_select", "sort_order"))
        return data


class AddonCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1, max_length=60)
    price: Money = Field(default=Decimal("0"), ge=0, le=2000, max_digits=10, decimal_places=2)
    is_available: bool = True
    sort_order: int = Field(default=0, ge=0, le=1000)


class AddonUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=60)
    price: Money | None = Field(default=None, ge=0, le=2000, max_digits=10, decimal_places=2)
    is_available: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=1000)

    @model_validator(mode="before")
    @classmethod
    def _required(cls, data: object) -> object:
        if isinstance(data, dict):
            _reject_nulls(data, ("name", "price", "is_available", "sort_order"))
        return data


class InventoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # null = not stock-tracked (always available unless switched off). 0 = sold out.
    quantity: int | None = Field(ge=0, le=100000)
    low_stock_threshold: int = Field(default=5, ge=0, le=1000)


# ---- Outputs ------------------------------------------------------------------


class CategoryOut(BaseModel):
    id: uuid.UUID
    name: str
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class VariantOut(BaseModel):
    id: uuid.UUID
    name: str
    price_delta: Decimal
    is_available: bool
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class AddonOut(BaseModel):
    id: uuid.UUID
    name: str
    price: Decimal
    is_available: bool
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class AddonGroupOut(BaseModel):
    id: uuid.UUID
    name: str
    min_select: int
    max_select: int
    sort_order: int
    addons: list[AddonOut]


class InventoryOut(BaseModel):
    quantity: int | None
    low_stock_threshold: int


class ItemOut(BaseModel):
    id: uuid.UUID
    food_category_id: uuid.UUID
    name: str
    description: str | None
    food_type: str
    base_price: Decimal
    image_url: str | None
    # is_available is the manual switch. in_stock comes from inventory. orderable is both together.
    is_available: bool
    in_stock: bool
    orderable: bool
    sort_order: int
    inventory: InventoryOut | None
    variants: list[VariantOut]
    addon_groups: list[AddonGroupOut]


class CategoryWithItems(CategoryOut):
    items: list[ItemOut]


class MenuOut(BaseModel):
    categories: list[CategoryWithItems]


# ---- Builders -----------------------------------------------------------------


def variant_out(variant: MenuItemVariant) -> VariantOut:
    return VariantOut.model_validate(variant)


def addon_group_out(group: MenuItemAddonGroup) -> AddonGroupOut:
    return AddonGroupOut(
        id=group.id,
        name=group.name,
        min_select=group.min_select,
        max_select=group.max_select,
        sort_order=group.sort_order,
        addons=[AddonOut.model_validate(addon) for addon in group.addons],
    )


def item_out(item: MenuItem, inventory: InventoryLevel | None, storage: ObjectStorage) -> ItemOut:
    in_stock = is_in_stock(inventory.quantity if inventory else None)
    return ItemOut(
        id=item.id,
        food_category_id=item.food_category_id,
        name=item.name,
        description=item.description,
        food_type=item.food_type,
        base_price=item.base_price,
        image_url=storage.public_url(item.image_key) if item.image_key else None,
        is_available=item.is_available,
        in_stock=in_stock,
        orderable=item.is_available and in_stock,
        sort_order=item.sort_order,
        inventory=InventoryOut(quantity=inventory.quantity, low_stock_threshold=inventory.low_stock_threshold)
        if inventory
        else None,
        variants=[variant_out(v) for v in item.variants],
        addon_groups=[addon_group_out(g) for g in item.addon_groups],
    )


def category_out(category: FoodCategory) -> CategoryOut:
    return CategoryOut.model_validate(category)
