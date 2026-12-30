/**
 * Server data for the booking and room pages, through TanStack Query.
 * @module composables/useBooking
 */
import { computed, toValue } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { createHold, fetchAvailability, fetchHold, releaseHold } from '@/api/booking'
import { fetchRoomType } from '@/api/catalog'

/** How often availability reloads while a guest is looking, so manager changes show up. */
export const AVAILABILITY_REFRESH_MS = 30_000

/**
 * Room types for a stay. Loads only while `enabled` is true, reloads every 30
 * seconds and when the window regains focus.
 * @param {import('vue').MaybeRefOrGetter<{checkIn: string, checkOut: string, guests: number}>} stay
 * @param {import('vue').MaybeRefOrGetter<boolean>} enabled Whether the stay is valid.
 */
export function useAvailability(stay, enabled) {
  return useQuery({
    queryKey: computed(() => {
      const { checkIn, checkOut, guests } = toValue(stay)
      return ['availability', checkIn, checkOut, guests]
    }),
    queryFn: () => fetchAvailability(toValue(stay)),
    enabled: computed(() => toValue(enabled)),
    refetchInterval: AVAILABILITY_REFRESH_MS,
    refetchOnWindowFocus: true,
  })
}

/**
 * One room type, by id. Doesn't retry, so a missing room shows at once and the
 * page offers "Try again" for the rest.
 * @param {import('vue').MaybeRefOrGetter<string>} id The room type.
 */
export function useRoomType(id) {
  return useQuery({
    queryKey: computed(() => ['room-types', String(toValue(id))]),
    queryFn: () => fetchRoomType(toValue(id)),
    retry: false,
  })
}

/** Hold a room, then reload availability and the guest's reservations. */
export function useCreateHold() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: createHold,
    onSuccess: (hold) => {
      queryClient.setQueryData(['hold', String(hold.id)], hold)
      queryClient.invalidateQueries({ queryKey: ['availability'] })
      queryClient.invalidateQueries({ queryKey: ['reservations'] })
    },
    onError: (error) => {
      if (error?.status === 409) queryClient.invalidateQueries({ queryKey: ['availability'] })
    },
  })
}

/** How often a paid hold reloads while Stripe's webhook confirms it. */
export const CONFIRMING_REFRESH_MS = 2_000

/**
 * One hold, by id.
 * @param {import('vue').MaybeRefOrGetter<string>} id The reservation id.
 * @param {import('vue').MaybeRefOrGetter<boolean>} [waitForConfirmation] When true, reloads every
 *   2 seconds until the hold is confirmed, because the webhook confirms it after payment.
 */
export function useHold(id, waitForConfirmation = false) {
  return useQuery({
    queryKey: computed(() => ['hold', String(toValue(id))]),
    queryFn: () => fetchHold(toValue(id)),
    refetchInterval: (query) =>
      toValue(waitForConfirmation) && query.state.data?.status === 'held'
        ? CONFIRMING_REFRESH_MS
        : false,
  })
}

/** Release a hold, then reload availability and the guest's reservations. */
export function useReleaseHold() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: releaseHold,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['availability'] })
      queryClient.invalidateQueries({ queryKey: ['reservations'] })
    },
  })
}
