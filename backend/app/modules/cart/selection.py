import uuid

from app.modules.cart.errors import InvalidOptionsError
from app.modules.menus.models import MenuItem, MenuItemAddon, MenuItemVariant


def validate_selection(
    item: MenuItem, variant_id: uuid.UUID | None, addon_ids: list[uuid.UUID]
) -> tuple[MenuItemVariant | None, list[MenuItemAddon]]:
    """Checks a customer's size and add-on choice against the dish's current menu rules."""
    if len(set(addon_ids)) != len(addon_ids):
        raise InvalidOptionsError("Each add-on can be chosen only once.")

    variant: MenuItemVariant | None = None
    if item.variants:
        if variant_id is None:
            raise InvalidOptionsError("Choose a size for this dish.")
        variant = next((candidate for candidate in item.variants if candidate.id == variant_id), None)
        if variant is None:
            raise InvalidOptionsError("That size is not available for this dish.")
        if not variant.is_available:
            raise InvalidOptionsError(f"The {variant.name} size is currently unavailable.")
    elif variant_id is not None:
        raise InvalidOptionsError("This dish does not have sizes.")

    addons_by_id = {addon.id: addon for group in item.addon_groups for addon in group.addons}
    chosen: list[MenuItemAddon] = []
    for addon_id in addon_ids:
        addon = addons_by_id.get(addon_id)
        if addon is None:
            raise InvalidOptionsError("One of the add-ons does not belong to this dish.")
        if not addon.is_available:
            raise InvalidOptionsError(f"{addon.name} is currently unavailable.")
        chosen.append(addon)

    for group in item.addon_groups:
        count = sum(1 for addon in chosen if addon.addon_group_id == group.id)
        if count < group.min_select:
            raise InvalidOptionsError(f"Choose at least {group.min_select} from {group.name}.")
        if count > group.max_select:
            raise InvalidOptionsError(f"Choose at most {group.max_select} from {group.name}.")

    return variant, chosen
