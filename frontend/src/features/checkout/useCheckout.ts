import { useQuery } from '@tanstack/react-query'
import { getQuote } from '@/services/checkoutService'

/** One quote per (address, coupon) pair. Quotes are cheap reads, so they are never cached for long. */
export function quoteOptions(addressId: string, couponCode: string | null) {
  return {
    queryKey: ['checkout', 'quote', addressId, couponCode] as const,
    queryFn: () => getQuote({ address_id: addressId, coupon_code: couponCode ?? undefined }),
    retry: false,
    staleTime: 0,
  }
}

export function useQuote(addressId: string | null, couponCode: string | null) {
  return useQuery({ ...quoteOptions(addressId ?? '', couponCode), enabled: Boolean(addressId) })
}
