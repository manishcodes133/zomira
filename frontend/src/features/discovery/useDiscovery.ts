import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as api from '@/services/discoveryService'
import type { DiscoveryFilters } from '@/types/discovery'

export const discoveryKeys = {
  home: ['discovery', 'home'] as const,
  search: (filters: DiscoveryFilters, offset: number) => ['discovery', 'search', filters, offset] as const,
  detail: (slug: string) => ['discovery', 'detail', slug] as const,
  favourites: ['discovery', 'favourites'] as const,
}

export const SEARCH_PAGE_SIZE = 12

export function useHome() {
  return useQuery({ queryKey: discoveryKeys.home, queryFn: api.getHome, staleTime: 60_000 })
}

export function useRestaurantSearch(filters: DiscoveryFilters, offset: number) {
  return useQuery({
    queryKey: discoveryKeys.search(filters, offset),
    queryFn: () => api.searchRestaurants(filters, SEARCH_PAGE_SIZE, offset),
    placeholderData: keepPreviousData,
  })
}

export function useRestaurantDetail(slug: string) {
  return useQuery({
    queryKey: discoveryKeys.detail(slug),
    queryFn: () => api.getRestaurantDetail(slug),
    enabled: Boolean(slug),
  })
}

export function useFavourites(offset: number) {
  return useQuery({
    queryKey: [...discoveryKeys.favourites, offset],
    queryFn: () => api.listFavourites(SEARCH_PAGE_SIZE, offset),
    placeholderData: keepPreviousData,
  })
}

/** Saving or removing a favourite refreshes every view that shows the flag. */
export function useToggleFavourite() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ restaurantId, saved }: { restaurantId: string; saved: boolean }) => {
      if (saved) await api.removeFavourite(restaurantId)
      else await api.saveFavourite(restaurantId)
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ['discovery'] })
    },
  })
}
