import { apiClient } from '@/services/apiClient'
import type { Quote, QuoteInput } from '@/types/commerce'

/** Prices the cart for an address. Nothing is saved; the backend recalculates every amount. */
export async function getQuote(input: QuoteInput): Promise<Quote> {
  const { data } = await apiClient.post<Quote>('/checkout/quote', input)
  return data
}
