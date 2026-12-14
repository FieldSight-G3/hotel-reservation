/**
 * Query hook for the signed-in guest's reservations.
 * @module composables/useMyReservations
 */
import { useQuery } from '@tanstack/vue-query'

import { fetchMyReservations } from '@/api/reservations'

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
