import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'

import { fetchModifyOptions } from '@/api/reservations'
import { modifyErrorMessage } from '@/composables/useModifyReservation'

const answeredCodes = ['modification_not_allowed', 'validation_error']

/** Find what's wrong with a requested stay before asking the server, which still validates it. */
export function stayProblem(stay) {
  if (!stay.check_in || !stay.check_out) return 'Choose check-in and check-out dates.'
  if (stay.check_out <= stay.check_in) return 'Choose a check-out date after check-in.'
  if (!(stay.guests >= 1)) return 'At least one guest is required.'
  return ''
}

/** Load every room type for the requested stay once it's complete, and reload when it changes. */
export function useModifyOptions(id, stay) {
  return useQuery({
    queryKey: ['reservations', 'modify-options', id, stay],
    queryFn: () => fetchModifyOptions(id.value, stay.value),
    enabled: computed(() => !stayProblem(stay.value)),
  })
}

/** Turn a failed options request into a message for the guest. */
export function optionsErrorMessage(error) {
  if (answeredCodes.includes(error?.body?.error?.code)) return modifyErrorMessage(error)
  return "We couldn't check availability. Please try again."
}
