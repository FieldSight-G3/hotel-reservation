/**
 * Role ranking, mirroring `apps/accounts/roles.py` on the API.
 *
 * Used only to decide what to show. The API enforces access on every endpoint.
 * @module auth/roles
 */

/** Roles from least to most access. Each includes the ones before it. */
export const ROLES = Object.freeze(['Guest', 'Manager', 'Admin'])

/**
 * Tell whether `role` is `required` or a higher role.
 * @param {string | null | undefined} role The user's role.
 * @param {string} required The minimum role.
 * @returns {boolean} `true` if the role ranks at or above `required`.
 */
export function roleAtLeast(role, required) {
  const have = ROLES.indexOf(role)
  const need = ROLES.indexOf(required)
  if (need === -1) throw new Error(`Unknown role: ${required}`)
  return have !== -1 && have >= need
}
