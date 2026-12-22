import type { Checkout } from '@/types/orders'

/**
 * Razorpay's hosted checkout script. It is loaded only when a customer pays online, from Razorpay's own domain.
 * The browser never decides that an order is paid: it reports the checkout result to the backend, which confirms it.
 */
const SCRIPT_URL = 'https://checkout.razorpay.com/v1/checkout.js'

export interface RazorpaySuccess {
  razorpay_order_id: string
  razorpay_payment_id: string
  razorpay_signature: string
}

type RazorpayInstance = { open(): void; on(event: 'payment.failed', handler: (response: unknown) => void): void }
type RazorpayConstructor = new (options: Record<string, unknown>) => RazorpayInstance

declare global {
  interface Window {
    Razorpay?: RazorpayConstructor
  }
}

let loading: Promise<RazorpayConstructor> | null = null

function loadScript(): Promise<RazorpayConstructor> {
  if (window.Razorpay) return Promise.resolve(window.Razorpay)
  loading ??= new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SCRIPT_URL
    script.async = true
    script.onload = () => (window.Razorpay ? resolve(window.Razorpay) : reject(new Error('Payment page did not load.')))
    script.onerror = () => {
      loading = null
      reject(new Error('Payment page could not be loaded. Check your connection and try again.'))
    }
    document.body.appendChild(script)
  })
  return loading
}

export interface CheckoutCallbacks {
  onSuccess: (response: RazorpaySuccess) => void
  onDismiss: () => void
  onFailure: (message: string) => void
}

/** Opens the Razorpay checkout modal for a backend-created gateway order. */
export async function openRazorpayCheckout(checkout: Checkout, callbacks: CheckoutCallbacks): Promise<void> {
  const Razorpay = await loadScript()
  const instance = new Razorpay({
    key: checkout.key_id,
    amount: checkout.amount_paise,
    currency: checkout.currency,
    name: 'ZOMIRA',
    description: checkout.description,
    order_id: checkout.provider_order_id,
    theme: { color: '#F06432' }, // brand primary; Razorpay's widget needs a literal colour
    handler: (response: RazorpaySuccess) => callbacks.onSuccess(response),
    modal: { ondismiss: () => callbacks.onDismiss() },
  })
  instance.on('payment.failed', () => callbacks.onFailure('The payment did not go through. You can try again.'))
  instance.open()
}
