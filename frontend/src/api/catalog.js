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

/**
 * @typedef {object} RoomType
 * @property {number} id
 * @property {string} name
 * @property {string} description
 * @property {number} max_guests
 * @property {string} nightly_price Dollars as a decimal string, for example "129.00".
 * @property {string[]} amenities Amenity names.
 */

/**
 * All room types, sorted by name.
 * @returns {Promise<RoomType[]>} The room types.
 */
export function fetchRoomTypes() {
  return apiFetch('/api/room-types/')
}

/**
 * Add a room type.
 * @param {Omit<RoomType, 'id'>} roomType The new room type.
 * @returns {Promise<RoomType>} The saved room type.
 */
export function createRoomType(roomType) {
  return apiFetch('/api/room-types/', { method: 'POST', body: JSON.stringify(roomType) })
}

/**
 * Change a room type. The API refuses a guest limit below a booked stay's guests.
 * @param {number} id The room type.
 * @param {Partial<Omit<RoomType, 'id'>>} changes The fields to change.
 * @returns {Promise<RoomType>} The saved room type.
 */
export function updateRoomType(id, changes) {
  return apiFetch(`/api/room-types/${id}/`, { method: 'PATCH', body: JSON.stringify(changes) })
}

/**
 * Delete a room type. The API refuses (409 `in_use`) while it still has rooms.
 * @param {number} id The room type.
 * @returns {Promise<null>} Nothing.
 */
export function deleteRoomType(id) {
  return apiFetch(`/api/room-types/${id}/`, { method: 'DELETE' })
}
