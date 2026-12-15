/**
 * Display formatting for dates and money.
 * @module utils/format
 */

/** The hotel's time zone. Stay dates are calendar dates there, as the server counts them. */
export const HOTEL_TIME_ZONE = 'America/Chicago'

const dateFormat = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium' })
const hotelDateFormat = new Intl.DateTimeFormat('en-US', {
  timeZone: HOTEL_TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit'
})
const timeFormat = new Intl.DateTimeFormat('en-US', { timeStyle: 'short' })
const moneyFormat = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

/**
 * Turn an API date (`YYYY-MM-DD`) into a local date, so it never shifts a day across time zones.
 * @param {string} isoDate Date from the API.
 * @returns {Date} Midnight local time on that date.
 */
export function parseDate(isoDate) {
  const [year, month, day] = isoDate.split('-').map(Number)
  return new Date(year, month - 1, day)
}

/**
 * Turn a local date into an API date (`YYYY-MM-DD`).
 * @param {Date} date The date, read in local time.
 * @returns {string} The API date.
 */
export function toIsoDate(date) {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

/**
 * Find the date at the hotel at a moment, whatever the guest's own time zone.
 * @param {Date} [now] The moment, now by default.
 * @returns {string} The hotel's date as an API date.
 */
export function hotelToday(now = new Date()) {
  const parts = Object.fromEntries(
    hotelDateFormat.formatToParts(now).map(({ type, value }) => [type, value])
  )
  return `${parts.year}-${parts.month}-${parts.day}`
}

/**
 * Move an API date by a number of days.
 * @param {string} isoDate Date from the API.
 * @param {number} days How many days later (negative for earlier).
 * @returns {string} The new API date.
 */
export function addDays(isoDate, days) {
  const date = parseDate(isoDate)
  date.setDate(date.getDate() + days)
  return toIsoDate(date)
}

/**
 * Format an API date for display, for example "Jan 5, 2027".
 * @param {string} isoDate Date from the API.
 * @returns {string} The formatted date.
 */
export function formatDate(isoDate) {
  return dateFormat.format(parseDate(isoDate))
}

/**
 * Format an API timestamp as a local time of day, for example "3:45 PM".
 * @param {string} isoTimestamp Timestamp from the API.
 * @returns {string} The formatted time.
 */
export function formatTime(isoTimestamp) {
  return timeFormat.format(new Date(isoTimestamp))
}

/**
 * Count the nights between check-in and check-out.
 * @param {string} checkIn Check-in date from the API.
 * @param {string} checkOut Check-out date from the API.
 * @returns {number} Number of nights.
 */
export function countNights(checkIn, checkOut) {
  const millisecondsPerDay = 24 * 60 * 60 * 1000
  return Math.round((parseDate(checkOut) - parseDate(checkIn)) / millisecondsPerDay)
}

/**
 * Write a count with a singular or plural word, for example "1 night" or "3 nights".
 * @param {number} count How many.
 * @param {string} word Singular form of the word.
 * @returns {string} The count and word.
 */
export function plural(count, word) {
  return count === 1 ? `1 ${word}` : `${count} ${word}s`
}

/**
 * Describe a price difference for a guest, for example "You pay $60.00 more".
 * @param {string | number} difference Positive to charge, negative to refund.
 * @returns {string} The description.
 */
export function differenceLabel(difference) {
  const amount = Number(difference)
  if (amount > 0) return `You pay ${formatMoney(amount)} more`
  if (amount < 0) return `You get ${formatMoney(-amount)} back`
  return 'No change in price'
}

/**
 * Format an API money amount (a decimal string such as "240.00") as US dollars.
 * @param {string | number} amount Amount from the API.
 * @returns {string} The formatted amount, for example "$240.00".
 */
export function formatMoney(amount) {
  return moneyFormat.format(Number(amount))
}
