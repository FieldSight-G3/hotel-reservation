import { useQuery } from '@tanstack/vue-query'

import { fetchMyReservation, fetchMyReservations } from '@/api/reservations'

/** Load the guest's reservations for the tab that is showing, and reload when the tab changes. */
export function useMyReservations(when) {
  return useQuery({
    queryKey: ['reservations', 'mine', when],
    queryFn: () => fetchMyReservations(when.value),
  })
}

/** Load one of the guest's reservations. */
export function useMyReservation(id) {
  return useQuery({
    queryKey: ['reservations', 'mine', 'detail', id],
    queryFn: () => fetchMyReservation(id.value),
  })
}
