import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { createRoomType, deleteRoomType, fetchRoomTypes, updateRoomType } from '@/api/catalog'

const ROOM_TYPES = ['room-types']

/** All room types, for the Manage screens. */
export function useRoomTypes() {
  return useQuery({ queryKey: ROOM_TYPES, queryFn: fetchRoomTypes })
}

/**
 * Add a room type, or change one when it has an `id`, then reload the list. The guests'
 * availability search is reloaded too, because it shows room types' prices and amenities.
 */
export function useSaveRoomType() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...fields }) => (id ? updateRoomType(id, fields) : createRoomType(fields)),
    onSuccess: () => refreshRoomTypes(queryClient),
  })
}

/** Delete a room type, then reload the list. */
export function useDeleteRoomType() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteRoomType,
    onSuccess: () => refreshRoomTypes(queryClient),
  })
}

/** Rooms show their type's name, so they're reloaded with it. */
function refreshRoomTypes(queryClient) {
  queryClient.invalidateQueries({ queryKey: ROOM_TYPES })
  queryClient.invalidateQueries({ queryKey: ['rooms'] })
  queryClient.invalidateQueries({ queryKey: ['availability'] })
}
