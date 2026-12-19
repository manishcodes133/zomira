import { useState } from 'react'
import { isAxiosError } from 'axios'
import { Modal } from '@/components/common/Modal'
import { FoodTypeMarker } from '@/features/discovery/components/FoodTypeMarker'
import { useAddToCart, useClearCart } from '@/features/cart/useCart'
import { getErrorCode, getErrorMessage } from '@/services/apiClient'
import type { MenuItem } from '@/types/menu'
import { formatRupees } from '@/utils/money'

const MAX_QUANTITY = 20

/** The restaurant the cart currently belongs to, as reported by the server in a cart conflict. */
function currentRestaurantFrom(error: unknown): string {
  if (isAxiosError(error)) {
    const details = (error.response?.data as { error?: { details?: { current_restaurant?: string } } } | undefined)?.error?.details
    if (details?.current_restaurant) return details.current_restaurant
  }
  return 'another restaurant'
}

interface Props {
  dish: MenuItem | null
  restaurantName: string
  onClose: () => void
}

/** Size and add-on picker. The chosen options are validated again by the server; this only helps the customer. */
export function AddToCartDialog({ dish, restaurantName, onClose }: Props) {
  return (
    <Modal open={dish !== null} title={dish ? `Add ${dish.name}` : 'Add to cart'} onClose={onClose}>
      {dish && <DishOptions key={dish.id} dish={dish} restaurantName={restaurantName} onDone={onClose} />}
    </Modal>
  )
}

function DishOptions({ dish, restaurantName, onDone }: { dish: MenuItem; restaurantName: string; onDone: () => void }) {
  const addToCart = useAddToCart()
  const clearCart = useClearCart()
  const [variantId, setVariantId] = useState<string | null>(null)
  const [addonIds, setAddonIds] = useState<string[]>([])
  const [quantity, setQuantity] = useState(1)
  const [problem, setProblem] = useState<string | null>(null)
  const [conflictWith, setConflictWith] = useState<string | null>(null)  // restaurant the cart belongs to

  const variant = dish.variants.find((candidate) => candidate.id === variantId) ?? null
  const chosenAddons = dish.addon_groups.flatMap((group) => group.addons).filter((addon) => addonIds.includes(addon.id))
  const unitPrice =
    Number(dish.base_price) + (variant ? Number(variant.price_delta) : 0) + chosenAddons.reduce((sum, addon) => sum + Number(addon.price), 0)

  const toggleAddon = (groupId: string, addonId: string, maxSelect: number) => {
    setAddonIds((current) => {
      if (current.includes(addonId)) return current.filter((id) => id !== addonId)
      const inGroup = dish.addon_groups
        .find((group) => group.id === groupId)
        ?.addons.filter((addon) => current.includes(addon.id)).length ?? 0
      if (inGroup >= maxSelect) return current
      return [...current, addonId]
    })
  }

  const localProblem = (): string | null => {
    if (dish.variants.length > 0 && !variantId) return 'Choose a size.'
    for (const group of dish.addon_groups) {
      const count = group.addons.filter((addon) => addonIds.includes(addon.id)).length
      if (count < group.min_select) return `Choose at least ${group.min_select} from ${group.name}.`
    }
    return null
  }

  const submit = async (replaceCart: boolean) => {
    setProblem(null)
    const check = localProblem()
    if (check) {
      setProblem(check)
      return
    }
    try {
      if (replaceCart) await clearCart.mutateAsync()
      await addToCart.mutateAsync({ menu_item_id: dish.id, variant_id: variantId, addon_ids: addonIds, quantity })
      onDone()
    } catch (error) {
      if (getErrorCode(error) === 'cart_restaurant_conflict') {
        setConflictWith(currentRestaurantFrom(error))
        return
      }
      setProblem(getErrorMessage(error))
    }
  }

  const pending = addToCart.isPending || clearCart.isPending

  if (conflictWith) {
    return (
      <div role="alertdialog" aria-label="Replace your cart?" className="flex flex-col gap-4">
        <p>
          Your cart has dishes from <strong>{conflictWith}</strong>. ZOMIRA checks out one restaurant at a time. Clear that
          cart and add <strong>{dish.name}</strong> from {restaurantName} instead?
        </p>
        {problem && (
          <p role="alert" className="text-sm text-error">
            {problem}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={() => setConflictWith(null)}
            className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background"
          >
            Keep my cart
          </button>
          <button
            type="button"
            onClick={() => void submit(true)}
            disabled={pending}
            className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
          >
            Clear cart and add
          </button>
        </div>
      </div>
    )
  }

  return (
    <form
      className="flex flex-col gap-6"
      onSubmit={(event) => {
        event.preventDefault()
        void submit(false)
      }}
    >
      <div className="flex items-start gap-3">
        <FoodTypeMarker foodType={dish.food_type} />
        <div>
          <p className="font-semibold">{dish.name}</p>
          {dish.description && <p className="text-sm text-muted">{dish.description}</p>}
        </div>
      </div>

      {dish.variants.length > 0 && (
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-1 text-sm font-semibold">Size</legend>
          {dish.variants.map((candidate) => (
            <label
              key={candidate.id}
              className={`flex items-center justify-between rounded-lg border px-3.5 py-2.5 ${
                candidate.is_available ? 'border-secondary/20' : 'border-secondary/10 text-muted'
              }`}
            >
              <span className="flex items-center gap-2">
                <input
                  type="radio"
                  name="variant"
                  value={candidate.id}
                  checked={variantId === candidate.id}
                  disabled={!candidate.is_available}
                  onChange={() => setVariantId(candidate.id)}
                />
                {candidate.name}
                {!candidate.is_available && <span className="text-xs">(unavailable)</span>}
              </span>
              <span className="text-sm">
                {Number(candidate.price_delta) > 0 ? `+${formatRupees(candidate.price_delta)}` : formatRupees(dish.base_price)}
              </span>
            </label>
          ))}
        </fieldset>
      )}

      {dish.addon_groups.map((group) => {
        const selected = group.addons.filter((addon) => addonIds.includes(addon.id)).length
        return (
          <fieldset key={group.id} className="flex flex-col gap-2">
            <legend className="mb-1 text-sm font-semibold">
              {group.name}
              <span className="ml-2 font-normal text-muted">
                {group.min_select > 0 ? `Required, choose ${group.min_select}` : 'Optional'}
                {group.max_select > 0 ? ` · up to ${group.max_select}` : ''}
              </span>
            </legend>
            {group.addons.map((addon) => {
              const checked = addonIds.includes(addon.id)
              const full = !checked && selected >= group.max_select
              return (
                <label
                  key={addon.id}
                  className={`flex items-center justify-between rounded-lg border px-3.5 py-2.5 ${
                    addon.is_available ? 'border-secondary/20' : 'border-secondary/10 text-muted'
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={!addon.is_available || full}
                      onChange={() => toggleAddon(group.id, addon.id, group.max_select)}
                    />
                    {addon.name}
                    {!addon.is_available && <span className="text-xs">(unavailable)</span>}
                  </span>
                  <span className="text-sm">+{formatRupees(addon.price)}</span>
                </label>
              )
            })}
          </fieldset>
        )
      })}

      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3" role="group" aria-label="Quantity">
          <button
            type="button"
            onClick={() => setQuantity((current) => Math.max(1, current - 1))}
            disabled={quantity <= 1}
            className="size-9 rounded-full border border-secondary/20 text-lg hover:bg-background disabled:opacity-40"
            aria-label="Decrease quantity"
          >
            −
          </button>
          <span className="w-6 text-center font-semibold" aria-live="polite">
            {quantity}
          </span>
          <button
            type="button"
            onClick={() => setQuantity((current) => Math.min(MAX_QUANTITY, current + 1))}
            disabled={quantity >= MAX_QUANTITY}
            className="size-9 rounded-full border border-secondary/20 text-lg hover:bg-background disabled:opacity-40"
            aria-label="Increase quantity"
          >
            +
          </button>
        </div>
        <span className="text-sm text-muted">Estimate: ₹{(unitPrice * quantity).toLocaleString('en-IN', { maximumFractionDigits: 2 })}</span>
      </div>

      {problem && (
        <p role="alert" className="rounded-lg bg-error/10 px-4 py-3 text-sm text-error">
          {problem}
        </p>
      )}

      <button
        type="submit"
        disabled={pending}
        className="rounded-lg bg-primary px-5 py-3 font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
      >
        {pending ? 'Adding…' : 'Add to cart'}
      </button>
    </form>
  )
}
