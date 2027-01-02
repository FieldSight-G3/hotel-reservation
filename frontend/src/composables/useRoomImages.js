import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, toValue } from 'vue'

import { deleteRoomImage, fetchRoomImages, uploadRoomImage } from '@/api/catalog'

const imagesKey = (roomId) => ['room-images', roomId]

/** The photos the server accepts, as the file picker and the checks before upload use them. */
export const PHOTO_RULES = {
  types: ['image/jpeg', 'image/png', 'image/webp'],
  maxBytes: 5 * 1024 * 1024,
  maxPerRoom: 10,
  altTextMaxLength: 150,
}

/**
 * A room's photos. `roomId` may be a ref; nothing loads while it is null (a room not saved yet).
 */
export function useRoomImages(roomId) {
  return useQuery({
    queryKey: computed(() => imagesKey(toValue(roomId))),
    queryFn: () => fetchRoomImages(toValue(roomId)),
    enabled: computed(() => toValue(roomId) != null),
  })
}

/** Upload a photo: `mutate({ roomId, file, altText })`. Reloads that room's photos. */
export function useUploadRoomImage() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ roomId, file, altText }) => uploadRoomImage(roomId, { file, altText }),
    onSuccess: (_, { roomId }) => queryClient.invalidateQueries({ queryKey: imagesKey(roomId) }),
  })
}

/** Remove a photo: `mutate({ roomId, imageId })`. Reloads that room's photos. */
export function useRemoveRoomImage() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ roomId, imageId }) => deleteRoomImage(roomId, imageId),
    onSuccess: (_, { roomId }) => queryClient.invalidateQueries({ queryKey: imagesKey(roomId) }),
  })
}
