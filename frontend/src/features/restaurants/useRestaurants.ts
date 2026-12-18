import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as api from '@/services/restaurantService'
import type { OperatingHours, Restaurant, RestaurantInput } from '@/types/restaurant'

export const restaurantKeys = {
  mine: ['restaurants', 'mine'] as const,
  detail: (id: string) => ['restaurants', 'detail', id] as const,
  categories: ['catalog', 'categories'] as const,
  cuisines: ['catalog', 'cuisines'] as const,
  review: (status: string) => ['admin', 'restaurants', status] as const,
}

export function useMyRestaurants() {
  return useQuery({ queryKey: restaurantKeys.mine, queryFn: () => api.listMyRestaurants(50, 0) })
}

export function useRestaurant(id: string) {
  return useQuery({ queryKey: restaurantKeys.detail(id), queryFn: () => api.getRestaurant(id), enabled: Boolean(id) })
}

export function useCatalog() {
  const categories = useQuery({ queryKey: restaurantKeys.categories, queryFn: api.listCategories, staleTime: 10 * 60_000 })
  const cuisines = useQuery({ queryKey: restaurantKeys.cuisines, queryFn: api.listCuisines, staleTime: 10 * 60_000 })
  return { categories, cuisines }
}

/** Mutations below write the server response into the detail cache and refresh the list, so the UI never shows stale status. */
export function useRestaurantMutations(id: string) {
  const queryClient = useQueryClient()

  const sync = (updated: Restaurant) => {
    queryClient.setQueryData(restaurantKeys.detail(id), updated)
    void queryClient.invalidateQueries({ queryKey: restaurantKeys.mine })
    return updated
  }

  return {
    update: useMutation({
      mutationFn: (input: RestaurantInput) => api.updateRestaurant(id, input),
      onSuccess: sync,
    }),
    submit: useMutation({ mutationFn: () => api.submitRestaurant(id), onSuccess: sync }),
    saveHours: useMutation({
      mutationFn: (days: OperatingHours[]) => api.replaceOperatingHours(id, days),
      onSuccess: sync,
    }),
    saveCategories: useMutation({
      mutationFn: (ids: string[]) => api.setRestaurantCategories(id, ids),
      onSuccess: sync,
    }),
    saveCuisines: useMutation({
      mutationFn: (ids: string[]) => api.setRestaurantCuisines(id, ids),
      onSuccess: sync,
    }),
    setAvailability: useMutation({
      mutationFn: (accepting: boolean) => api.setAvailability(id, accepting),
      onSuccess: sync,
    }),
  }
}

export function useCreateRestaurant() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: RestaurantInput) => api.createRestaurant(input),
    onSuccess: (created) => {
      queryClient.setQueryData(restaurantKeys.detail(created.id), created)
      void queryClient.invalidateQueries({ queryKey: restaurantKeys.mine })
    },
  })
}
