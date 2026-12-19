import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as api from '@/services/addressService'
import type { AddressInput } from '@/types/commerce'

export const addressesKey = ['addresses'] as const

export function useAddresses(enabled = true) {
  return useQuery({ queryKey: addressesKey, queryFn: api.listAddresses, enabled })
}

/** Address changes can change which address a quote uses, so checkout quotes are refreshed too. */
function useAddressMutation<TInput>(mutationFn: (input: TInput) => Promise<unknown>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: addressesKey })
      void queryClient.invalidateQueries({ queryKey: ['checkout'] })
    },
  })
}

export function useCreateAddress() {
  return useAddressMutation((input: AddressInput) => api.createAddress(input))
}

export function useUpdateAddress() {
  return useAddressMutation(({ id, input }: { id: string; input: Partial<AddressInput> }) => api.updateAddress(id, input))
}

export function useDeleteAddress() {
  return useAddressMutation((id: string) => api.deleteAddress(id))
}
