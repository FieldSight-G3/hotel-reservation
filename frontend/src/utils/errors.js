/**
 * Turn API errors into messages a person can act on.
 * @module utils/errors
 */
import { ApiError } from '@/api/client'

/**
 * Errors split into per-field messages and general messages.
 * @typedef {object} FormErrors
 * @property {Record<string, string[]>} fields Messages keyed by field name.
 * @property {string[]} general Messages not tied to a field.
 * @property {string[]} codes Machine-readable error codes, for example `account_closed`.
 */

/** Error code the API uses when someone signs in to a closed account. */
export const ACCOUNT_CLOSED = 'account_closed'

/**
 * Message for a failed GitHub sign-in, from the `?error=` code allauth adds
 * to the callback URL. `account_closed` has its own notice component.
 * @param {unknown} code The error code.
 * @returns {string} What to tell the person.
 */
export function githubErrorMessage(code) {
  if (code === 'cancelled' || code === 'denied') return 'GitHub sign-in was cancelled.'
  return "GitHub sign-in didn't go through. The link may have expired, so please try again."
}

const STATUS_MESSAGES = {
  401: 'Your session has ended. Please sign in again.',
  403: 'You do not have permission to do that.',
  404: 'We could not find what you were looking for.',
  409: 'That changed while you were working. Please try again.',
  429: 'Too many attempts. Please wait a moment and try again.',
}

/**
 * Read an error from the API (`{error: {code, message, fields?}}`, see
 * `docs/api-errors.md`), allauth (`{errors: [{param, message}]}`) or plain DRF
 * (`{field: [msg]}` or `{detail: msg}`) into {@link FormErrors}.
 * Never exposes stack traces or raw server output.
 * @param {unknown} error What the API call threw.
 * @returns {FormErrors} Messages to show.
 */
export function toFormErrors(error) {
  /** @type {FormErrors} */
  const result = { fields: {}, general: [], codes: [] }
  const add = (field, message) => {
    if (!message) return
    if (field) (result.fields[field] ??= []).push(String(message))
    else result.general.push(String(message))
  }

  if (!(error instanceof ApiError)) {
    add(null, 'We could not reach the server. Check your connection and try again.')
    return result
  }

  const body = error.body
  if (body?.error && typeof body.error === 'object') {
    if (body.error.code) result.codes.push(String(body.error.code))
    add(null, body.error.message)
    for (const [field, messages] of Object.entries(body.error.fields ?? {})) {
      for (const message of [messages].flat()) add(field, message)
    }
  } else if (body && Array.isArray(body.errors)) {
    for (const item of body.errors) {
      if (item.code) result.codes.push(item.code)
      add(item.param, item.message)
    }
  } else if (body && typeof body === 'object') {
    for (const [key, value] of Object.entries(body)) {
      if (key === 'detail' || key === 'non_field_errors') {
        for (const message of [value].flat()) add(null, message)
      } else if (Array.isArray(value)) {
        for (const message of value) {
          if (typeof message === 'string') add(key, message)
        }
      } else if (value && typeof value === 'object') {
        // Nested serializer, for example preferences.bed_type.
        for (const [inner, messages] of Object.entries(value)) {
          for (const message of [messages].flat()) add(`${key}.${inner}`, message)
        }
      }
    }
  }

  if (!result.general.length && !Object.keys(result.fields).length) {
    add(
      null,
      STATUS_MESSAGES[error.status] ??
        (error.status >= 500
          ? 'Something went wrong on our side. Please try again.'
          : 'Please check the form and try again.'),
    )
  }
  return result
}

/**
 * Accept only same-site paths for post-sign-in redirects, so a crafted
 * `?next=` link cannot send someone to another site.
 * @param {unknown} next Candidate path from the query string.
 * @param {string} [fallback] Path to use otherwise.
 * @returns {string} A safe in-app path.
 */
export function safeNext(next, fallback = '/') {
  if (typeof next !== 'string') return fallback
  if (!next.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) return fallback
  return next
}
