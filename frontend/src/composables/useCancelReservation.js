/**
 * Mutation hook for cancelling a reservation.
 * @module composables/useCancelReservation
 */
import { useMutation, useQueryClient } from '@tanstack/vue-query'

import { cancelReservation } from '@/api/reservations'

/**
 * Cancel a reservation, then reload every reservation list so the new status shows everywhere.
 * The mutation doesn't wait for the reload: a cancelled stay leaves the upcoming list, and the
 * caller's success callback has to run before its card is removed.
 * @returns {import('@tanstack/vue-query').UseMutationReturnType<object, Error, number, unknown>} The mutation state.
 */
export function useCancelReservation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: cancelReservation,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['reservations'] })
    }
  })
}

/**
 * Turn a failed cancellation into a message a guest can act on.
 * @param {import('@/api/client').ApiError} error The error from the cancel request.
 * @returns {string} A friendly message.
 */
export function cancelErrorMessage(error) {
  if (error?.status === 409) {
    return 'This reservation can no longer be cancelled.'
  }
  return "We couldn't cancel this reservation. Please try again."
}
