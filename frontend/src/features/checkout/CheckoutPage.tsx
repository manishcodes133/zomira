import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { useQueryClient } from '@tanstack/react-query'
import { useAddresses } from '@/features/addresses/useAddresses'
import { useCart } from '@/features/cart/useCart'
import { openRazorpayCheckout } from '@/features/checkout/razorpayCheckout'
import { quoteOptions, useQuote } from '@/features/checkout/useCheckout'
import { FoodTypeMarker } from '@/features/discovery/components/FoodTypeMarker'
import { usePlaceOrder, useVerifyPayment } from '@/features/orders/useOrders'
import { getErrorMessage } from '@/services/apiClient'
import type { Issue } from '@/types/commerce'
import type { PaymentMethod } from '@/types/orders'
import { formatRupees } from '@/utils/money'
import { newRequestId } from '@/utils/ids'

/**
 * Checkout at /checkout. Every amount shown comes from the server's quote, and the order is created by the server.
 * Online payments are confirmed by the server before the order counts as paid.
 */
export default function CheckoutPage() {
  const cart = useCart()
  const addresses = useAddresses()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const placeOrder = usePlaceOrder()
  const verifyPayment = useVerifyPayment()
  const [chosenAddressId, setChosenAddressId] = useState<string | null>(null)
  const [appliedCoupon, setAppliedCoupon] = useState<string | null>(null)
  const [couponInput, setCouponInput] = useState('')
  const [couponError, setCouponError] = useState<string | null>(null)
  const [applying, setApplying] = useState(false)
  const [paymentMethod, setPaymentMethod] = useState<PaymentMethod>('razorpay')
  // One id per checkout attempt: a double click sends the same id, so only one order is created.
  const [requestId] = useState(newRequestId)
  const [placeError, setPlaceError] = useState<string | null>(null)

  const defaultAddress = addresses.data?.find((address) => address.is_default) ?? addresses.data?.[0] ?? null
  const addressId = chosenAddressId ?? defaultAddress?.id ?? null
  const quote = useQuote(addressId, appliedCoupon)

  if (cart.isPending || addresses.isPending) {
    return (
      <div className="mx-auto max-w-5xl space-y-4 px-4 py-10" aria-busy="true" aria-label="Loading checkout">
        <div className="h-8 w-1/3 animate-pulse rounded bg-secondary/10" />
        <div className="h-60 animate-pulse rounded-card bg-secondary/5" />
      </div>
    )
  }

  if (cart.isError || addresses.isError) {
    return (
      <p role="alert" className="mx-auto max-w-md px-4 py-24 text-center text-error">
        {getErrorMessage(cart.error ?? addresses.error)}
      </p>
    )
  }

  if (cart.data.lines.length === 0) {
    return (
      <section className="mx-auto flex max-w-md flex-col items-center gap-3 px-4 py-24 text-center">
        <h1 className="text-2xl font-extrabold">Your cart is empty</h1>
        <Link to="/restaurants" className="font-semibold text-primary-dark underline underline-offset-4">
          Browse restaurants
        </Link>
      </section>
    )
  }

  const submitOrder = async () => {
    if (!addressId) return
    setPlaceError(null)
    try {
      const result = await placeOrder.mutateAsync({
        address_id: addressId,
        coupon_code: appliedCoupon ?? undefined,
        payment_method: paymentMethod,
        client_request_id: requestId,
      })
      const orderId = result.order.id
      if (!result.checkout) {
        navigate(`/orders/${orderId}`)
        return
      }
      // Online: the modal reports back; the server decides whether the order is paid.
      const finish = () => navigate(`/orders/${orderId}`)
      await openRazorpayCheckout(result.checkout, {
        onSuccess: (response) => {
          verifyPayment.mutate({ id: orderId, input: response }, { onSettled: finish })
        },
        onDismiss: finish,
        onFailure: (message) => setPlaceError(message),
      })
    } catch (error) {
      setPlaceError(getErrorMessage(error))
    }
  }

  const applyCoupon = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const code = couponInput.trim().toUpperCase()
    if (!code || !addressId) return
    setCouponError(null)
    setApplying(true)
    try {
      // Fetching the quote first means an invalid code is rejected before it replaces the current one.
      await queryClient.fetchQuery(quoteOptions(addressId, code))
      setAppliedCoupon(code)
      setCouponInput('')
    } catch (error) {
      setCouponError(getErrorMessage(error))
    } finally {
      setApplying(false)
    }
  }

  return (
    <section className="mx-auto flex max-w-5xl flex-col gap-8 px-4 py-10 sm:px-6">
      <header>
        <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">Checkout</p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight">Review your order</h1>
      </header>

      <div className="grid gap-8 lg:grid-cols-[1fr_340px]">
        <div className="flex flex-col gap-6">
          <section aria-labelledby="address-heading" className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5">
            <div className="flex items-center justify-between gap-2">
              <h2 id="address-heading" className="text-lg font-bold">
                Deliver to
              </h2>
              <Link to="/account/addresses" className="text-sm font-semibold text-primary-dark hover:underline">
                Manage addresses
              </Link>
            </div>
            {addresses.data.length === 0 ? (
              <p className="text-sm text-muted">
                You have no saved address.{' '}
                <Link to="/account/addresses" className="font-semibold text-primary-dark underline underline-offset-4">
                  Add one
                </Link>{' '}
                to continue.
              </p>
            ) : (
              <fieldset className="flex flex-col gap-2">
                <legend className="sr-only">Delivery address</legend>
                {addresses.data.map((address) => (
                  <label
                    key={address.id}
                    className={`flex cursor-pointer gap-3 rounded-lg border p-3.5 ${
                      addressId === address.id ? 'border-primary bg-primary/5' : 'border-secondary/20'
                    }`}
                  >
                    <input
                      type="radio"
                      name="address"
                      className="mt-1"
                      checked={addressId === address.id}
                      onChange={() => setChosenAddressId(address.id)}
                    />
                    <span className="text-sm">
                      <span className="font-semibold">{address.label ?? 'Address'}</span>
                      <span className="block text-muted">
                        {[address.line1, address.line2, address.city, address.postal_code].filter(Boolean).join(', ')}
                      </span>
                    </span>
                  </label>
                ))}
              </fieldset>
            )}
          </section>

          <section aria-labelledby="coupon-heading" className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5">
            <h2 id="coupon-heading" className="text-lg font-bold">
              Coupon
            </h2>
            {quote.data?.coupon ? (
              <div className="flex items-center justify-between gap-3 rounded-lg bg-success/10 px-4 py-3 text-sm">
                <span>
                  <span className="font-semibold text-success">{quote.data.coupon.code}</span> applied
                  {quote.data.coupon.description ? ` · ${quote.data.coupon.description}` : ''}
                </span>
                <button
                  type="button"
                  onClick={() => setAppliedCoupon(null)}
                  className="font-semibold text-secondary hover:underline"
                >
                  Remove
                </button>
              </div>
            ) : (
              <form onSubmit={(event) => void applyCoupon(event)} className="flex gap-2">
                <label className="sr-only" htmlFor="coupon-code">
                  Coupon code
                </label>
                <input
                  id="coupon-code"
                  value={couponInput}
                  onChange={(event) => setCouponInput(event.target.value)}
                  maxLength={32}
                  placeholder="Enter coupon code"
                  className="min-w-0 flex-1 rounded-lg border border-secondary/20 bg-surface px-3.5 py-2.5 uppercase"
                  aria-invalid={couponError ? true : undefined}
                  aria-describedby={couponError ? 'coupon-error' : undefined}
                />
                <button
                  type="submit"
                  disabled={!couponInput.trim() || applying || !addressId}
                  className="rounded-lg border border-secondary/20 px-4 py-2.5 text-sm font-semibold hover:bg-background disabled:opacity-50"
                >
                  {applying ? 'Checking…' : 'Apply'}
                </button>
              </form>
            )}
            {couponError && (
              <p id="coupon-error" role="alert" className="text-sm text-error">
                {couponError}
              </p>
            )}
          </section>

          <section aria-labelledby="items-heading" className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5">
            <h2 id="items-heading" className="text-lg font-bold">
              From {cart.data.restaurant?.name}
            </h2>
            <ul className="flex flex-col gap-2 text-sm">
              {cart.data.lines.map((line) => (
                <li key={line.id} className="flex justify-between gap-3">
                  <span className="flex items-center gap-2">
                    <FoodTypeMarker foodType={line.food_type} />
                    {line.quantity} × {line.name}
                    {line.variant ? ` (${line.variant.name})` : ''}
                  </span>
                  <span className="font-semibold">{formatRupees(line.line_total)}</span>
                </li>
              ))}
            </ul>
            <Link to="/cart" className="w-fit text-sm font-semibold text-primary-dark hover:underline">
              Edit cart
            </Link>
          </section>
        </div>

        <aside aria-label="Price details" className="flex h-fit flex-col gap-4 rounded-card border border-secondary/10 bg-surface p-5">
          <h2 className="text-lg font-bold">Price details</h2>

          {!addressId && <p className="text-sm text-muted">Choose a delivery address to see the total.</p>}

          {addressId && quote.isPending && (
            <div className="space-y-2" aria-busy="true" aria-label="Calculating your total">
              <div className="h-4 w-full animate-pulse rounded bg-secondary/10" />
              <div className="h-4 w-2/3 animate-pulse rounded bg-secondary/10" />
            </div>
          )}

          {addressId && quote.isError && (
            <p role="alert" className="text-sm text-error">
              {getErrorMessage(quote.error)}
            </p>
          )}

          {quote.data && (
            <>
              <dl className="flex flex-col gap-2 text-sm">
                <Row label="Item total" value={formatRupees(quote.data.totals.subtotal)} />
                {Number(quote.data.totals.discount) > 0 && (
                  <Row label="Coupon discount" value={`−${formatRupees(quote.data.totals.discount)}`} />
                )}
                <Row label={`GST (${quote.data.totals.tax_percent}% on food)`} value={formatRupees(quote.data.totals.tax)} />
                <Row
                  label="Delivery fee"
                  value={Number(quote.data.totals.delivery_fee) === 0 ? 'Free' : formatRupees(quote.data.totals.delivery_fee)}
                />
              </dl>
              <div className="flex justify-between border-t border-secondary/10 pt-3 text-base font-bold">
                <dt>To pay</dt>
                <dd>{formatRupees(quote.data.totals.total)}</dd>
              </div>

              {quote.data.issues.length > 0 && <IssueList issues={quote.data.issues} />}

              <fieldset className="flex flex-col gap-2">
                <legend className="mb-1 text-sm font-semibold">Payment</legend>
                {(
                  [
                    ['razorpay', 'Pay online', 'Cards, UPI, netbanking and wallets through Razorpay.'],
                    ['cod', 'Cash on delivery', 'Pay in cash when your order arrives. Available for smaller orders.'],
                  ] as const
                ).map(([value, label, help]) => (
                  <label
                    key={value}
                    className={`flex cursor-pointer gap-3 rounded-lg border p-3 text-sm ${
                      paymentMethod === value ? 'border-primary bg-primary/5' : 'border-secondary/20'
                    }`}
                  >
                    <input
                      type="radio"
                      name="payment-method"
                      value={value}
                      className="mt-1"
                      checked={paymentMethod === value}
                      onChange={() => setPaymentMethod(value)}
                    />
                    <span>
                      <span className="block font-semibold">{label}</span>
                      <span className="text-muted">{help}</span>
                    </span>
                  </label>
                ))}
              </fieldset>

              {quote.data.can_place_order && (
                <button
                  type="button"
                  onClick={() => void submitOrder()}
                  disabled={placeOrder.isPending || verifyPayment.isPending}
                  className="rounded-lg bg-primary px-5 py-3 font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
                >
                  {placeOrder.isPending ? 'Placing order…' : paymentMethod === 'cod' ? 'Place order' : `Pay ${formatRupees(quote.data.totals.total)}`}
                </button>
              )}
              {placeError && (
                <p role="alert" className="text-sm text-error">
                  {placeError}
                </p>
              )}
            </>
          )}
        </aside>
      </div>
    </section>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-muted">{label}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  )
}

function IssueList({ issues }: { issues: Issue[] }) {
  return (
    <div role="status" className="flex flex-col gap-2">
      {issues.map((issue) => (
        <p key={issue.code + issue.message} className="rounded-lg bg-warning/10 px-3 py-2 text-sm text-warning">
          {issue.message}
        </p>
      ))}
    </div>
  )
}
