/**
 * Mutation hook for changing a reservation to a new stay.
 * @module composables/useModifyReservation
 */
import { useMutation, useQueryClient } from '@tanstack/vue-query'

import { modifyReservation } from '@/api/reservations'

const errorMessages = {
  modification_not_allowed: 'This reservation can no longer be changed.',
  upgrade_pending:
    'You already have a change waiting for payment. To start again, cancel it in My reservations, ' +
    'where it shows as Awaiting payment, or wait for its hold to run out.',
  room_unavailable:
    'That room was just booked for your dates. Please choose another room or different dates.'
}

/**
 * Change a reservation, then reload every reservation query, so the lists and room options show
 * the result whether the change worked or the room was just taken.
 * @returns {import('@tanstack/vue-query').UseMutationReturnType<object, Error, {id: number, change: object}, unknown>} The mutation state.
 */
export function useModifyReservation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, change }) => modifyReservation(id, change),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['reservations'] })
  })
}

/**
 * Turn a failed change into a message a guest can act on.
 * @param {import('@/api/client').ApiError} error The error from the change request.
 * @returns {string} A friendly message.
 */
export function modifyErrorMessage(error) {
  const body = error?.body?.error
  const fallback = "We couldn't change this reservation. Please try again."
  return errorMessages[body?.code] ?? body?.message ?? fallback
}
