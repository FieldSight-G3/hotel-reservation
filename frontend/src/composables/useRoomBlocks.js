import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { createRoomBlock, deleteRoomBlock, fetchRoomBlocks } from '@/api/catalog'

const blocksKey = (roomId) => ['room-blocks', roomId]

/** One room's current and upcoming blocks. */
export function useRoomBlocks(roomId) {
  return useQuery({ queryKey: blocksKey(roomId), queryFn: () => fetchRoomBlocks(roomId) })
}

/**
 * Close the room for some dates, then reload its blocks and the guests' availability search,
 * which stops offering the room for those dates.
 */
export function useAddRoomBlock(roomId) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (block) => createRoomBlock(roomId, block),
    onSuccess: () => refreshBlocks(queryClient, roomId),
  })
}

/** Remove one of the room's blocks, then reload its blocks and the availability search. */
export function useRemoveRoomBlock(roomId) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (blockId) => deleteRoomBlock(roomId, blockId),
    onSuccess: () => refreshBlocks(queryClient, roomId),
  })
}

function refreshBlocks(queryClient, roomId) {
  queryClient.invalidateQueries({ queryKey: blocksKey(roomId) })
  queryClient.invalidateQueries({ queryKey: ['availability'] })
}
