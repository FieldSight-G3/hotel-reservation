/**
 * The signed-in user's profile (`/api/users/me/`).
 * @module api/users
 */
import { apiFetch } from './client'

/**
 * Profile returned by the API.
 * @typedef {object} Profile
 * @property {number} id User id.
 * @property {string} email Sign-in email (read-only).
 * @property {string} first_name First name.
 * @property {string} last_name Last name.
 * @property {string} phone Phone number.
 * @property {Record<string, any>} preferences Stay preferences.
 * @property {'Guest' | 'Manager' | 'Admin' | null} role The user's role.
 * @property {string} date_joined ISO timestamp.
 */

const ME = '/api/users/me/'

/**
 * Fetch the signed-in user's profile.
 * @returns {Promise<Profile>} The profile.
 */
export function getMe() {
  return apiFetch(ME)
}

/**
 * Update part of the profile.
 * @param {Partial<Profile>} changes Fields to change; `preferences` may hold just some keys.
 * @returns {Promise<Profile>} The updated profile.
 */
export function updateMe(changes) {
  return apiFetch(ME, { method: 'PATCH', body: JSON.stringify(changes) })
}

/**
 * Close (deactivate) the account and end the session.
 * @returns {Promise<null>} Resolves when done.
 */
export function closeAccount() {
  return apiFetch(ME, { method: 'DELETE' })
}
