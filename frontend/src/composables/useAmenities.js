import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { createAmenity, deleteAmenity, fetchAmenities, updateAmenity } from '@/api/catalog'

const AMENITIES = ['amenities']

/** All amenities, for the Manage screens. */
export function useAmenities() {
  return useQuery({ queryKey: AMENITIES, queryFn: fetchAmenities })
}

/**
 * Add an amenity, or rename one when it has an `id`, then reload the list. Room types and the
 * guests' availability search are reloaded too, because they show amenities by name.
 */
export function useSaveAmenity() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, name }) => (id ? updateAmenity(id, { name }) : createAmenity({ name })),
    onSuccess: () => refreshCatalog(queryClient),
  })
}

/** Delete an amenity, then reload the list and the room types that listed it. */
export function useDeleteAmenity() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteAmenity,
    onSuccess: () => refreshCatalog(queryClient),
  })
}

function refreshCatalog(queryClient) {
  queryClient.invalidateQueries({ queryKey: AMENITIES })
  queryClient.invalidateQueries({ queryKey: ['room-types'] })
  queryClient.invalidateQueries({ queryKey: ['availability'] })
}
