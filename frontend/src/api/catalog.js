/**
 * Room catalog API calls for the Manage screens. The contract is in `docs/rooms-api.md`.
 * Anyone may read; only Managers and Admins may change anything.
 * @module api/catalog
 */
import { apiFetch } from '@/api/client'

/**
 * All amenities, sorted by name.
 * @returns {Promise<{id: number, name: string}[]>} The amenities.
 */
export function fetchAmenities() {
  return apiFetch('/api/amenities/')
}

/**
 * Add an amenity.
 * @param {{name: string}} amenity The new amenity.
 * @returns {Promise<{id: number, name: string}>} The saved amenity.
 */
export function createAmenity({ name }) {
  return apiFetch('/api/amenities/', { method: 'POST', body: JSON.stringify({ name }) })
}

/**
 * Rename an amenity. Room types that list it show the new name.
 * @param {number} id The amenity.
 * @param {{name: string}} changes The new name.
 * @returns {Promise<{id: number, name: string}>} The saved amenity.
 */
export function updateAmenity(id, { name }) {
  return apiFetch(`/api/amenities/${id}/`, { method: 'PATCH', body: JSON.stringify({ name }) })
}

/**
 * Delete an amenity. Room types that list it stop listing it.
 * @param {number} id The amenity.
 * @returns {Promise<null>} Nothing.
 */
export function deleteAmenity(id) {
  return apiFetch(`/api/amenities/${id}/`, { method: 'DELETE' })
}
