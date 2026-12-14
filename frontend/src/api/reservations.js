/**
 * API calls for the signed-in guest's own reservations.
 * @module api/reservations
 */
import { apiFetch } from '@/api/client'

/**
 * Fetch the signed-in guest's upcoming or past reservations.
 * @param {'upcoming' | 'past'} when Which reservations to list.
 * @returns {Promise<object[]>} The guest's reservations, soonest first.
 */
export function fetchMyReservations(when) {
  return apiFetch(`/api/me/reservations/?when=${when}`)
}

/**
 * Fetch one of the signed-in guest's reservations.
 * @param {number} id Reservation id.
 * @returns {Promise<object>} The reservation.
 */
export function fetchMyReservation(id) {
  return apiFetch(`/api/me/reservations/${id}/`)
}

/**
 * Fetch every room type for a requested new stay, with availability and the price difference.
 * @param {number} id Reservation being changed.
 * @param {{check_in: string, check_out: string, guests: number}} stay The requested new stay.
 * @returns {Promise<object[]>} One option per room type.
 */
export function fetchModifyOptions(id, stay) {
  const params = new URLSearchParams(stay)
  return apiFetch(`/api/reservations/${id}/modify-options/?${params}`)
}

/**
 * Cancel one of the signed-in guest's reservations. The server applies the cancellation policy.
 * @param {number} id Reservation id.
 * @returns {Promise<object>} The cancelled reservation, including the refund amount.
 */
export function cancelReservation(id) {
  return apiFetch(`/api/reservations/${id}/cancel/`, { method: 'POST' })
}
