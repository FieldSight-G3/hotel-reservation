import { apiFetch } from '@/api/client'

/** Fetch the signed-in guest's upcoming or past reservations. */
export function fetchMyReservations(when) {
  return apiFetch(`/api/me/reservations/?when=${when}`)
}

/** Fetch one of the signed-in guest's reservations. */
export function fetchMyReservation(id) {
  return apiFetch(`/api/me/reservations/${id}/`)
}

/** Fetch every room type for a requested new stay, with availability and the price difference. */
export function fetchModifyOptions(id, stay) {
  const params = new URLSearchParams(stay)
  return apiFetch(`/api/reservations/${id}/modify-options/?${params}`)
}

/**
 * Change a reservation. The reply is `changed`, or `payment_required` with an upgrade hold, its
 * amount due and the Stripe client secret to pay it with.
 */
export function modifyReservation(id, change) {
  return apiFetch(`/api/reservations/${id}/`, { method: 'PATCH', body: JSON.stringify(change) })
}

/** Cancel one of the signed-in guest's reservations. The server applies the cancellation policy. */
export function cancelReservation(id) {
  return apiFetch(`/api/reservations/${id}/cancel/`, { method: 'POST' })
}
