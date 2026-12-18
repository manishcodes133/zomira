import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as api from '@/services/menuService'
import type { ItemInput, ItemPatch } from '@/types/menu'

export const menuKeys = {
  tree: (restaurantId: string) => ['menu', restaurantId] as const,
}

export function useMenu(restaurantId: string) {
  return useQuery({
    queryKey: menuKeys.tree(restaurantId),
    queryFn: () => api.getMenu(restaurantId),
    enabled: Boolean(restaurantId),
  })
}

/**
 * Every write refetches the whole menu tree. The tree is small enough for that, and it keeps derived
 * values such as `orderable` consistent without duplicating server logic in the client.
 */
export function useMenuMutations(restaurantId: string) {
  const queryClient = useQueryClient()
  const refresh = () => queryClient.invalidateQueries({ queryKey: menuKeys.tree(restaurantId) })

  return {
    createCategory: useMutation({
      mutationFn: (input: { name: string; sort_order?: number }) => api.createCategory(restaurantId, input),
      onSuccess: refresh,
    }),
    updateCategory: useMutation({
      mutationFn: (vars: { categoryId: string; input: { name?: string; sort_order?: number } }) =>
        api.updateCategory(restaurantId, vars.categoryId, vars.input),
      onSuccess: refresh,
    }),
    deleteCategory: useMutation({
      mutationFn: (categoryId: string) => api.deleteCategory(restaurantId, categoryId),
      onSuccess: refresh,
    }),
    createItem: useMutation({
      mutationFn: (input: ItemInput) => api.createItem(restaurantId, input),
      onSuccess: refresh,
    }),
    updateItem: useMutation({
      mutationFn: (vars: { itemId: string; input: ItemPatch }) => api.updateItem(restaurantId, vars.itemId, vars.input),
      onSuccess: refresh,
    }),
    deleteItem: useMutation({
      mutationFn: (itemId: string) => api.deleteItem(restaurantId, itemId),
      onSuccess: refresh,
    }),
    uploadImage: useMutation({
      mutationFn: (vars: { itemId: string; file: File }) => api.uploadItemImage(restaurantId, vars.itemId, vars.file),
      onSuccess: refresh,
    }),
    removeImage: useMutation({
      mutationFn: (itemId: string) => api.removeItemImage(restaurantId, itemId),
      onSuccess: refresh,
    }),
    setInventory: useMutation({
      mutationFn: (vars: { itemId: string; quantity: number | null; low_stock_threshold: number }) =>
        api.setInventory(restaurantId, vars.itemId, {
          quantity: vars.quantity,
          low_stock_threshold: vars.low_stock_threshold,
        }),
      onSuccess: refresh,
    }),
    // Options: one mutation per operation, all sharing the same refresh.
    options: {
      createVariant: useMutation({
        mutationFn: (vars: { itemId: string; name: string; price_delta: string }) =>
          api.createVariant(restaurantId, vars.itemId, { name: vars.name, price_delta: vars.price_delta }),
        onSuccess: refresh,
      }),
      updateVariant: useMutation({
        mutationFn: (vars: { itemId: string; variantId: string; is_available: boolean }) =>
          api.updateVariant(restaurantId, vars.itemId, vars.variantId, { is_available: vars.is_available }),
        onSuccess: refresh,
      }),
      deleteVariant: useMutation({
        mutationFn: (vars: { itemId: string; variantId: string }) =>
          api.deleteVariant(restaurantId, vars.itemId, vars.variantId),
        onSuccess: refresh,
      }),
      createAddonGroup: useMutation({
        mutationFn: (vars: { itemId: string; name: string; min_select: number; max_select: number }) =>
          api.createAddonGroup(restaurantId, vars.itemId, {
            name: vars.name,
            min_select: vars.min_select,
            max_select: vars.max_select,
          }),
        onSuccess: refresh,
      }),
      deleteAddonGroup: useMutation({
        mutationFn: (vars: { itemId: string; groupId: string }) =>
          api.deleteAddonGroup(restaurantId, vars.itemId, vars.groupId),
        onSuccess: refresh,
      }),
      createAddon: useMutation({
        mutationFn: (vars: { itemId: string; groupId: string; name: string; price: string }) =>
          api.createAddon(restaurantId, vars.itemId, vars.groupId, { name: vars.name, price: vars.price }),
        onSuccess: refresh,
      }),
      updateAddon: useMutation({
        mutationFn: (vars: { itemId: string; groupId: string; addonId: string; is_available: boolean }) =>
          api.updateAddon(restaurantId, vars.itemId, vars.groupId, vars.addonId, { is_available: vars.is_available }),
        onSuccess: refresh,
      }),
      deleteAddon: useMutation({
        mutationFn: (vars: { itemId: string; groupId: string; addonId: string }) =>
          api.deleteAddon(restaurantId, vars.itemId, vars.groupId, vars.addonId),
        onSuccess: refresh,
      }),
    },
  }
}

export type MenuMutations = ReturnType<typeof useMenuMutations>
