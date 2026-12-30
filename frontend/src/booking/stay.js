/**
 * The booking draft: the stay and room type a guest has picked so far.
 *
 * The draft lives in the page's URL query (`check_in`, `check_out`, `guests`,
 * `room_type`, `step`), so a refresh, the back button, a shared link and a
 * sign-in detour (`/login?next=…`) all bring the guest back to the same place.
 * The rules match `docs/booking-api.md`; the server checks them again.
 * @module booking/stay
 */
import { addDays, hotelToday, plural } from '@/utils/format'

/**
 * Most guests the picker offers. Not a booking rule: the server only checks
 * the chosen room type's capacity, the same as `validate_stay` does for changes.
 */
export const MAX_GUESTS = 10

/** Booking steps, in order. */
export const STEPS = ['stay', 'room', 'review']

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/

/**
 * A guest's choices so far. Empty strings and `null` mean "not picked yet".
 * @typedef {object} Draft
 * @property {string} checkIn `YYYY-MM-DD` or `''`.
 * @property {string} checkOut `YYYY-MM-DD` or `''`.
 * @property {number} guests From 1 to {@link MAX_GUESTS}.
 * @property {number | null} roomTypeId The chosen room type.
 */

function firstString(value) {
  const first = Array.isArray(value) ? value[0] : value
  return typeof first === 'string' ? first : ''
}

/** A `YYYY-MM-DD` date that's on the calendar, or `''`. */
function isoDate(value) {
  const text = firstString(value)
  if (!ISO_DATE.test(text)) return ''
  // A day like February 30 parses but rolls over, so it has to read back the same.
  const date = new Date(`${text}T00:00:00Z`)
  return !Number.isNaN(date.getTime()) && date.toISOString().startsWith(text) ? text : ''
}

function positiveInt(value) {
  const text = firstString(value)
  return /^\d+$/.test(text) && Number(text) > 0 ? Number(text) : null
}

/**
 * Read a draft from a route query, ignoring anything malformed.
 * @param {Record<string, unknown>} query The route's query.
 * @returns {Draft} The draft.
 */
export function readDraft(query) {
  const guests = positiveInt(query.guests)
  return {
    checkIn: isoDate(query.check_in),
    checkOut: isoDate(query.check_out),
    guests: guests && guests <= MAX_GUESTS ? guests : 1,
    roomTypeId: positiveInt(query.room_type),
  }
}

/**
 * Write a draft as a route query, leaving out what isn't picked.
 * @param {Draft} draft The draft.
 * @param {string} [step] The step to show.
 * @returns {Record<string, string>} The query.
 */
export function draftQuery(draft, step) {
  const query = {}
  if (draft.checkIn) query.check_in = draft.checkIn
  if (draft.checkOut) query.check_out = draft.checkOut
  query.guests = String(draft.guests)
  if (draft.roomTypeId) query.room_type = String(draft.roomTypeId)
  if (step) query.step = step
  return query
}

/**
 * Check a stay against the hotel's rules.
 * @param {Draft} draft The draft.
 * @param {string} [today] Today at the hotel, `YYYY-MM-DD`.
 * @returns {{check_in?: string, check_out?: string, guests?: string}} A message per problem.
 */
export function stayErrors(draft, today = hotelToday()) {
  const errors = {}
  if (!draft.checkIn) errors.check_in = 'Choose a check-in date.'
  else if (draft.checkIn < today) errors.check_in = 'Check-in must be today or later.'

  if (!draft.checkOut) errors.check_out = 'Choose a check-out date.'
  else if (draft.checkIn && draft.checkOut <= draft.checkIn) {
    errors.check_out = 'Check-out must be after check-in.'
  }

  if (!Number.isInteger(draft.guests) || draft.guests < 1 || draft.guests > MAX_GUESTS) {
    errors.guests = `Choose from 1 to ${MAX_GUESTS} guests.`
  }
  return errors
}

/**
 * Whether a stay passes every rule.
 * @param {Draft} draft The draft.
 * @param {string} [today] Today at the hotel.
 * @returns {boolean} True when the stay can be searched.
 */
export function isStayValid(draft, today) {
  return Object.keys(stayErrors(draft, today)).length === 0
}

/**
 * Why a room type can't be booked for a stay.
 * @param {{max_guests: number}} option An unavailable room type from `GET /api/availability/`.
 * @param {number} guests Guests in the stay.
 * @returns {string} The reason, for the guest.
 */
export function unavailableReason(option, guests) {
  return guests > option.max_guests
    ? `Sleeps at most ${plural(option.max_guests, 'guest')}`
    : 'Fully booked for these dates'
}

/**
 * The step to show: the one asked for, moved back to the first step whose
 * earlier choices are missing.
 * @param {unknown} requested The `step` query value.
 * @param {Draft} draft The draft.
 * @param {string} [today] Today at the hotel.
 * @returns {'stay' | 'room' | 'review'} The step.
 */
export function currentStep(requested, draft, today) {
  const wanted = STEPS.includes(firstString(requested)) ? firstString(requested) : 'stay'
  if (wanted === 'stay' || !isStayValid(draft, today)) return 'stay'
  if (wanted === 'review' && !draft.roomTypeId) return 'room'
  return wanted
}

/**
 * The earliest check-out for a check-in, for the date picker's minimum.
 * @param {string} checkIn `YYYY-MM-DD` or `''`.
 * @param {string} [today] Today at the hotel.
 * @returns {string} `YYYY-MM-DD`.
 */
export function earliestCheckOut(checkIn, today = hotelToday()) {
  return addDays(checkIn || today, 1)
}
