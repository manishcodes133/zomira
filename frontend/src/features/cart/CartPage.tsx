import { Link } from 'react-router'
import { FoodTypeMarker } from '@/features/discovery/components/FoodTypeMarker'
import { useClearCart, useCart, useRemoveCartLine, useUpdateCartLine } from '@/features/cart/useCart'
import { getErrorMessage } from '@/services/apiClient'
import type { CartLine, Issue } from '@/types/commerce'
import { formatRupees } from '@/utils/money'

const MAX_QUANTITY = 20

/** The signed-in customer's cart at /cart. Every problem is shown here and re-checked at checkout. */
export default function CartPage() {
  const { data: cart, isPending, isError, error, refetch } = useCart()
  const clearCart = useClearCart()

  if (isPending) {
    return (
      <div className="mx-auto max-w-4xl space-y-4 px-4 py-10" aria-busy="true" aria-label="Loading your cart">
        <div className="h-8 w-1/3 animate-pulse rounded bg-secondary/10" />
        <div className="h-40 animate-pulse rounded-card bg-secondary/5" />
      </div>
    )
  }

  if (isError) {
    return (
      <section className="mx-auto flex max-w-md flex-col items-center gap-4 px-4 py-24 text-center">
        <p role="alert" className="text-error">
          {getErrorMessage(error)}
        </p>
        <button
          type="button"
          onClick={() => void refetch()}
          className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background"
        >
          Try again
        </button>
      </section>
    )
  }

  if (cart.lines.length === 0 || !cart.restaurant) {
    return (
      <section className="mx-auto flex max-w-md flex-col items-center gap-3 px-4 py-24 text-center">
        <h1 className="text-2xl font-extrabold">Your cart is empty</h1>
        <p className="text-muted">Add dishes from a restaurant to get started.</p>
        <Link to="/restaurants" className="mt-2 font-semibold text-primary-dark underline underline-offset-4">
          Browse restaurants
        </Link>
      </section>
    )
  }

  return (
    <section className="mx-auto flex max-w-5xl flex-col gap-8 px-4 py-10 sm:px-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">Your cart</p>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight">
            From{' '}
            <Link to={`/restaurants/${cart.restaurant.slug}`} className="text-primary-dark underline underline-offset-4">
              {cart.restaurant.name}
            </Link>
          </h1>
        </div>
        <button
          type="button"
          onClick={() => clearCart.mutate()}
          disabled={clearCart.isPending}
          className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background disabled:opacity-60"
        >
          Clear cart
        </button>
      </header>

      {clearCart.isError && (
        <p role="alert" className="text-sm text-error">
          {getErrorMessage(clearCart.error)}
        </p>
      )}

      <div className="grid gap-8 lg:grid-cols-[1fr_300px]">
        <ul className="flex flex-col divide-y divide-secondary/10 rounded-card border border-secondary/10 bg-surface">
          {cart.lines.map((line) => (
            <CartLineRow key={line.id} line={line} />
          ))}
        </ul>

        <aside aria-label="Order summary" className="flex h-fit flex-col gap-4 rounded-card border border-secondary/10 bg-surface p-5">
          <h2 className="text-lg font-bold">Summary</h2>
          <dl className="flex justify-between text-sm">
            <dt className="text-muted">Items ({cart.item_count})</dt>
            <dd className="font-semibold">{formatRupees(cart.subtotal)}</dd>
          </dl>
          <p className="text-xs text-muted">Taxes, delivery and any coupon are calculated at checkout.</p>

          {cart.issues.length > 0 && <IssueList issues={cart.issues} />}

          {cart.can_checkout ? (
            <Link
              to="/checkout"
              className="rounded-lg bg-primary px-5 py-3 text-center font-semibold text-white hover:bg-primary-dark"
            >
              Continue to checkout
            </Link>
          ) : (
            <button
              type="button"
              disabled
              className="rounded-lg bg-secondary/10 px-5 py-3 font-semibold text-muted"
              aria-describedby="checkout-blocked"
            >
              Continue to checkout
            </button>
          )}
          {!cart.can_checkout && (
            <p id="checkout-blocked" className="text-sm text-muted">
              Fix the problems above to continue.
            </p>
          )}
        </aside>
      </div>
    </section>
  )
}

function CartLineRow({ line }: { line: CartLine }) {
  const update = useUpdateCartLine()
  const remove = useRemoveCartLine()
  const busy = update.isPending || remove.isPending
  const failure = update.error ?? remove.error

  return (
    <li className="flex flex-col gap-3 p-4 sm:flex-row sm:items-start sm:justify-between">
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <div className="flex items-center gap-2">
          <FoodTypeMarker foodType={line.food_type} />
          <h3 className="font-semibold">{line.name}</h3>
        </div>
        {line.variant && <p className="text-sm text-muted">Size: {line.variant.name}</p>}
        {line.addons.length > 0 && (
          <p className="text-sm text-muted">Add-ons: {line.addons.map((addon) => addon.name).join(', ')}</p>
        )}
        <p className="text-sm text-muted">{formatRupees(line.unit_price)} each</p>
        {line.issues.map((issue) => (
          <IssueText key={issue.code + issue.message} issue={issue} />
        ))}
        {failure && (
          <p role="alert" className="text-sm text-error">
            {getErrorMessage(failure)}
          </p>
        )}
      </div>

      <div className="flex items-center justify-between gap-4 sm:flex-col sm:items-end">
        <div className="flex items-center gap-2" role="group" aria-label={`Quantity of ${line.name}`}>
          <button
            type="button"
            onClick={() => update.mutate({ lineId: line.id, quantity: line.quantity - 1 })}
            disabled={busy || line.quantity <= 1}
            aria-label="Decrease quantity"
            className="size-8 rounded-full border border-secondary/20 hover:bg-background disabled:opacity-40"
          >
            −
          </button>
          <span className="w-6 text-center font-semibold" aria-live="polite">
            {line.quantity}
          </span>
          <button
            type="button"
            onClick={() => update.mutate({ lineId: line.id, quantity: line.quantity + 1 })}
            disabled={busy || line.quantity >= MAX_QUANTITY}
            aria-label="Increase quantity"
            className="size-8 rounded-full border border-secondary/20 hover:bg-background disabled:opacity-40"
          >
            +
          </button>
        </div>
        <span className="w-24 text-right font-semibold">{formatRupees(line.line_total)}</span>
        <button
          type="button"
          onClick={() => remove.mutate(line.id)}
          disabled={busy}
          className="text-sm font-semibold text-error hover:underline disabled:opacity-60"
        >
          Remove
        </button>
      </div>
    </li>
  )
}

function IssueList({ issues }: { issues: Issue[] }) {
  return (
    <div className="flex flex-col gap-2" role="status">
      {issues.map((issue) => (
        <IssueText key={issue.code} issue={issue} />
      ))}
    </div>
  )
}

function IssueText({ issue }: { issue: Issue }) {
  return <p className="rounded-lg bg-warning/10 px-3 py-2 text-sm text-warning">{issue.message}</p>
}
