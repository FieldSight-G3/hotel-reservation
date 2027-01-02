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

/**
 * @typedef {object} Room
 * @property {number} id
 * @property {string} number For example "204".
 * @property {number} floor
 * @property {number} room_type The room type's id.
 * @property {string} room_type_name Read only.
 * @property {boolean} is_active Inactive rooms can't be booked.
 */

/**
 * All rooms, inactive ones included for Managers, sorted by number.
 * @returns {Promise<Room[]>} The rooms.
 */
export function fetchRooms() {
  return apiFetch('/api/rooms/')
}

/**
 * Add a room.
 * @param {Pick<Room, 'number' | 'floor' | 'room_type' | 'is_active'>} room The new room.
 * @returns {Promise<Room>} The saved room.
 */
export function createRoom(room) {
  return apiFetch('/api/rooms/', { method: 'POST', body: JSON.stringify(room) })
}

/**
 * Change a room. The API refuses a room type too small for a booked stay in it.
 * @param {number} id The room.
 * @param {Partial<Pick<Room, 'number' | 'floor' | 'room_type' | 'is_active'>>} changes The
 *   fields to change.
 * @returns {Promise<Room>} The saved room.
 */
export function updateRoom(id, changes) {
  return apiFetch(`/api/rooms/${id}/`, { method: 'PATCH', body: JSON.stringify(changes) })
}

/**
 * Delete a room. The API refuses (409 `in_use`) once it has reservations.
 * @param {number} id The room.
 * @returns {Promise<null>} Nothing.
 */
export function deleteRoom(id) {
  return apiFetch(`/api/rooms/${id}/`, { method: 'DELETE' })
}

/**
 * @typedef {object} RoomImage
 * @property {number} id
 * @property {number} room The room's id.
 * @property {string} url The photo's path on this site, for an `<img src>`.
 * @property {string} alt_text What a screen reader says instead of the photo.
 */

/**
 * A room's photos in upload order; the first is the cover.
 * @param {number} roomId The room.
 * @returns {Promise<RoomImage[]>} The photos.
 */
export function fetchRoomImages(roomId) {
  return apiFetch(`/api/rooms/${roomId}/images/`)
}

/**
 * Upload a photo of a room: JPEG, PNG or WebP, up to 5 MB.
 * @param {number} roomId The room.
 * @param {{file: File, altText: string}} photo The file and its description.
 * @returns {Promise<RoomImage>} The saved photo.
 */
export function uploadRoomImage(roomId, { file, altText }) {
  const body = new FormData()
  body.append('image', file)
  body.append('alt_text', altText)
  return apiFetch(`/api/rooms/${roomId}/images/`, { method: 'POST', body })
}

/**
 * Remove a photo of a room.
 * @param {number} roomId The room.
 * @param {number} imageId The photo.
 * @returns {Promise<null>} Nothing.
 */
export function deleteRoomImage(roomId, imageId) {
  return apiFetch(`/api/rooms/${roomId}/images/${imageId}/`, { method: 'DELETE' })
}

/**
 * @typedef {object} RoomBlock
 * @property {number} id
 * @property {number} room The room's id.
 * @property {string} start_date The first closed night, `YYYY-MM-DD`.
 * @property {string} end_date The day the room can be booked again, `YYYY-MM-DD`.
 * @property {string} reason May be empty.
 */

/**
 * A room's current and upcoming blocks, by start date. Managers and Admins only.
 * @param {number} roomId The room.
 * @returns {Promise<RoomBlock[]>} The blocks.
 */
export function fetchRoomBlocks(roomId) {
  return apiFetch(`/api/rooms/${roomId}/blocks/`)
}

/**
 * Close a room for some dates. The API refuses dates that overlap a booking or another block.
 * @param {number} roomId The room.
 * @param {Pick<RoomBlock, 'start_date' | 'end_date' | 'reason'>} block The dates and reason.
 * @returns {Promise<RoomBlock>} The saved block.
 */
export function createRoomBlock(roomId, block) {
  return apiFetch(`/api/rooms/${roomId}/blocks/`, { method: 'POST', body: JSON.stringify(block) })
}

/**
 * Remove a block, so the room can be booked for those dates again.
 * @param {number} roomId The room.
 * @param {number} blockId The block.
 * @returns {Promise<null>} Nothing.
 */
export function deleteRoomBlock(roomId, blockId) {
  return apiFetch(`/api/rooms/${roomId}/blocks/${blockId}/`, { method: 'DELETE' })
}
