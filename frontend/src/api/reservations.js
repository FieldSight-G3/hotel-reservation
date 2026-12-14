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
