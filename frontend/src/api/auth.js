/**
 * Calls to django-allauth's headless API ("browser" client, session cookies).
 *
 * allauth answers with `{ status, data, meta }` on success and
 * `{ status, errors: [{ code, message, param }] }` on failure. A 401 is not
 * an error here: it means "not signed in" (or "sign-in step still pending").
 * @module api/auth
 */
import { ApiError, apiFetch, getCookie } from './client'

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''

/** Root of allauth's headless endpoints. */
export const AUTH_PREFIX = '/api/auth/browser/v1'

/**
 * Normalized sign-in state.
 * @typedef {object} AuthState
 * @property {boolean} isAuthenticated Whether the session is signed in.
 * @property {object | null} user allauth's user summary, when signed in.
 * @property {Array<{id: string, is_pending?: boolean, provider?: object}>} flows
 *   Sign-in flows; a pending `provider_signup` flow means GitHub sign-in needs an email.
 */

/**
 * Turn an allauth response (200 or 401) into an {@link AuthState}.
 * @param {any} body Parsed response body.
 * @returns {AuthState} The sign-in state.
 */
function toAuthState(body) {
  return {
    isAuthenticated: Boolean(body?.meta?.is_authenticated),
    user: body?.data?.user ?? null,
    flows: body?.data?.flows ?? [],
  }
}

/**
 * Run an auth request, treating 401 as a normal "not signed in" answer.
 * @param {string} path Path under {@link AUTH_PREFIX}.
 * @param {RequestInit} [options] Fetch options.
 * @returns {Promise<AuthState>} The resulting sign-in state.
 */
async function authRequest(path, options) {
  try {
    return toAuthState(await apiFetch(`${AUTH_PREFIX}${path}`, options))
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return toAuthState(error.body)
    throw error
  }
}

/**
 * Fetch allauth's configuration. Also sets the `csrftoken` cookie.
 * @returns {Promise<{providers: Array<{id: string, name: string}>}>} Enabled social providers.
 */
export async function getConfig() {
  const body = await apiFetch(`${AUTH_PREFIX}/config`)
  return { providers: body?.data?.socialaccount?.providers ?? [] }
}

/**
 * Read the current session.
 * @returns {Promise<AuthState>} The sign-in state.
 */
export function getSession() {
  return authRequest('/auth/session')
}

/**
 * Sign in with email and password.
 * @param {{email: string, password: string}} credentials The form values.
 * @returns {Promise<AuthState>} The sign-in state.
 * @throws {ApiError} 400 with field errors when the credentials are wrong.
 */
export function login(credentials) {
  return authRequest('/auth/login', { method: 'POST', body: JSON.stringify(credentials) })
}

/**
 * Create an account with email and password, and sign in.
 * @param {{email: string, password: string}} details The form values.
 * @returns {Promise<AuthState>} The sign-in state.
 * @throws {ApiError} 400 with field errors (email taken, weak password).
 */
export function signup(details) {
  return authRequest('/auth/signup', { method: 'POST', body: JSON.stringify(details) })
}

/**
 * Finish a GitHub sign-in that needs an email address.
 * @param {{email: string}} details The form values.
 * @returns {Promise<AuthState>} The sign-in state.
 */
export function providerSignup(details) {
  return authRequest('/auth/provider/signup', { method: 'POST', body: JSON.stringify(details) })
}

/**
 * Sign out. allauth answers 401, which is the expected result.
 * @returns {Promise<AuthState>} The (signed-out) state.
 */
export function logout() {
  return authRequest('/auth/session', { method: 'DELETE' })
}

/**
 * Start an OAuth sign-in by submitting a real form, so the browser leaves
 * for the provider. A `fetch` cannot follow that redirect.
 * @param {string} provider Provider id, for example `"github"`.
 * @param {string} callbackPath App path to return to, for example `/auth/callback?next=/profile`.
 * @param {Document} [doc] Document to build the form in (injectable for tests).
 * @returns {HTMLFormElement} The submitted form.
 */
export function redirectToProvider(provider, callbackPath, doc = document) {
  const form = doc.createElement('form')
  form.method = 'POST'
  form.action = `${BASE_URL}${AUTH_PREFIX}/auth/provider/redirect`
  const fields = {
    provider,
    callback_url: callbackPath,
    process: 'login',
    csrfmiddlewaretoken: getCookie('csrftoken') ?? '',
  }
  for (const [name, value] of Object.entries(fields)) {
    const input = doc.createElement('input')
    input.type = 'hidden'
    input.name = name
    input.value = value
    form.appendChild(input)
  }
  doc.body.appendChild(form)
  form.submit()
  return form
}
