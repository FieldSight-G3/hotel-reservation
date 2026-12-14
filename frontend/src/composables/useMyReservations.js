/**
 * Query hooks for the signed-in guest's reservations.
 * @module composables/useMyReservations
 */
import { useQuery } from '@tanstack/vue-query'

import { fetchMyReservation, fetchMyReservations } from '@/api/reservations'

/**
 * Load the guest's reservations for the tab that is showing, and reload when the tab changes.
 * @param {import('vue').Ref<'upcoming' | 'past'>} when Which tab is showing.
 * @returns {import('@tanstack/vue-query').UseQueryReturnType<object[], Error>} The query state.
 */
export function useMyReservations(when) {
  return useQuery({
    queryKey: ['reservations', 'mine', when],
    queryFn: () => fetchMyReservations(when.value)
  })
}

/**
 * Load one of the guest's reservations.
 * @param {import('vue').Ref<number>} id Reservation id.
 * @returns {import('@tanstack/vue-query').UseQueryReturnType<object, Error>} The query state.
 */
export function useMyReservation(id) {
  return useQuery({
    queryKey: ['reservations', 'mine', 'detail', id],
    queryFn: () => fetchMyReservation(id.value)
  })
}
