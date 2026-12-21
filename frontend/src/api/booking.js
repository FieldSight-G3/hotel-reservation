/**
 * Booking API calls. The contract is in `docs/booking-api.md`.
 * @module api/booking
 */
import { apiFetch } from '@/api/client'

/**
 * Build the availability URL. Parameters are always in the same order.
 * @param {{checkIn: string, checkOut: string, guests: number}} stay The stay.
 * @returns {string} The path with its query.
 */
export function availabilityPath({ checkIn, checkOut, guests }) {
  const params = new URLSearchParams({
    check_in: checkIn,
    check_out: checkOut,
    guests: String(guests),
  })
  return `/api/availability/?${params}`
}

/** Fetch every room type for a stay, with whether it's free and what the stay costs. */
export function fetchAvailability(stay) {
  return apiFetch(availabilityPath(stay))
}

/** Hold a room of a type for 15 minutes. The server picks the room and the price. */
export function createHold({ roomTypeId, checkIn, checkOut, guests }) {
  return apiFetch('/api/reservations/', {
    method: 'POST',
    body: JSON.stringify({
      room_type_id: roomTypeId,
      check_in: checkIn,
      check_out: checkOut,
      guests,
    }),
  })
}

/** Fetch one of the signed-in guest's reservations, such as a hold after a refresh. */
export function fetchHold(id) {
  return apiFetch(`/api/me/reservations/${id}/`)
}

/** Release a hold the guest doesn't want. Nothing was paid, so there is no refund. */
export function releaseHold(id) {
  return apiFetch(`/api/reservations/${id}/cancel/`, { method: 'POST' })
}
