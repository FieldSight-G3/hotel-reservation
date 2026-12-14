/**
 * Query hook for the room options when changing a reservation.
 * @module composables/useModifyOptions
 */
import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'

import { fetchModifyOptions } from '@/api/reservations'

/**
 * Find what's missing or wrong in a requested stay before asking the server about it.
 * The server still validates it fully.
 * @param {{check_in?: string, check_out?: string, guests: number}} stay The requested new stay.
 * @returns {string} A message for the guest, or an empty string when the stay is complete.
 */
export function stayProblem(stay) {
  if (!stay.check_in || !stay.check_out) return 'Choose check-in and check-out dates.'
  if (stay.check_out <= stay.check_in) return 'Choose a check-out date after check-in.'
  if (!(stay.guests >= 1)) return 'At least one guest is required.'
  return ''
}

/**
 * Load every room type for the requested stay, and reload whenever the stay changes.
 * Nothing is requested until the stay is complete.
 * @param {import('vue').Ref<number>} id Reservation being changed.
 * @param {import('vue').Ref<{check_in: string, check_out: string, guests: number}>} stay The requested new stay.
 * @returns {import('@tanstack/vue-query').UseQueryReturnType<object[], Error>} The query state.
 */
export function useModifyOptions(id, stay) {
  return useQuery({
    queryKey: ['reservations', 'modify-options', id, stay],
    queryFn: () => fetchModifyOptions(id.value, stay.value),
    enabled: computed(() => !stayProblem(stay.value))
  })
}
