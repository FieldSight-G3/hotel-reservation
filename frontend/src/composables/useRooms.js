import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { createRoom, deleteRoom, fetchRooms, updateRoom } from '@/api/catalog'

const ROOMS = ['rooms']

/** All rooms, inactive ones included, for the Manage screens. */
export function useRooms() {
  return useQuery({ queryKey: ROOMS, queryFn: fetchRooms })
}

/**
 * Add a room, or change one when it has an `id`, then reload the list. The guests' availability
 * search is reloaded too, because adding a room or making one inactive changes what's free.
 */
export function useSaveRoom() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...fields }) => (id ? updateRoom(id, fields) : createRoom(fields)),
    onSuccess: () => refreshRooms(queryClient),
  })
}

/** Delete a room, then reload the list. */
export function useDeleteRoom() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteRoom,
    onSuccess: () => refreshRooms(queryClient),
  })
}

function refreshRooms(queryClient) {
  queryClient.invalidateQueries({ queryKey: ROOMS })
  queryClient.invalidateQueries({ queryKey: ['availability'] })
}
