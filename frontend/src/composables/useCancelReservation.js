import { useMutation, useQueryClient } from '@tanstack/vue-query'

import { cancelReservation } from '@/api/reservations'

/**
 * Cancel a reservation, then reload the reservation lists.
 * It doesn't wait for the reload, so the caller's success callback runs before the card leaves.
 */
export function useCancelReservation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: cancelReservation,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['reservations'] })
    },
  })
}

/** Turn a failed cancellation into a message a guest can act on. */
export function cancelErrorMessage(error) {
  if (error?.status === 409) {
    return 'This reservation can no longer be cancelled.'
  }
  return "We couldn't cancel this reservation. Please try again."
}
