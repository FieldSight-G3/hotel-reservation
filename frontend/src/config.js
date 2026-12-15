/**
 * App-wide settings read from Vite environment variables.
 * @module config
 */

/**
 * Where guests write to reopen a closed account (and for other help).
 * Set `VITE_SUPPORT_EMAIL` in `frontend/.env.local` or the build environment.
 * The default uses the reserved `.example` domain so a missing setting is obvious.
 * @type {string}
 */
export const SUPPORT_EMAIL = import.meta.env.VITE_SUPPORT_EMAIL || 'support@willow.example'
