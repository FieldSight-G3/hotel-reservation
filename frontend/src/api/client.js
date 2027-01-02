/**
 * Thin fetch wrapper for the Django API.
 *
 * Sends cookies, adds the CSRF token on unsafe methods and throws an
 * {@link ApiError} for non-2xx responses so TanStack Query can surface it.
 * @module api/client
 */

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''

/** Error thrown for non-2xx API responses. */
export class ApiError extends Error {
  /**
   * @param {number} status HTTP status code.
   * @param {unknown} body Parsed JSON error body, if any.
   */
  constructor(status, body) {
    super(`API request failed with status ${status}`)
    this.status = status
    this.body = body
  }
}

/**
 * Read a cookie value by name.
 * @param {string} name Cookie name.
 * @returns {string | undefined} The cookie value, if set.
 */
export function getCookie(name) {
  return document.cookie
    .split('; ')
    .find((row) => row.startsWith(`${name}=`))
    ?.split('=')[1]
}

/**
 * Call the API and return the parsed JSON body.
 * @param {string} path Path starting with `/api/`.
 * @param {RequestInit} [options] Fetch options.
 * @returns {Promise<any>} Parsed JSON, or `null` for empty responses.
 */
export async function apiFetch(path, options = {}) {
  const method = (options.method ?? 'GET').toUpperCase()
  const headers = new Headers(options.headers)
  // A FormData body (a file upload) sets its own multipart Content-Type with the boundary.
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = getCookie('csrftoken')
    if (csrf) headers.set('X-CSRFToken', csrf)
  }

  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    method,
    headers,
    credentials: 'include',
  })
  const text = await response.text()
  const body = text ? JSON.parse(text) : null
  if (!response.ok) throw new ApiError(response.status, body)
  return body
}
