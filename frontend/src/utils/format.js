/** The hotel's time zone. Stay dates are calendar dates there, as the server counts them. */
export const HOTEL_TIME_ZONE = 'America/Chicago'

const dateFormat = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium' })
const hotelDateFormat = new Intl.DateTimeFormat('en-US', {
  timeZone: HOTEL_TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
})
const timeFormat = new Intl.DateTimeFormat('en-US', { timeStyle: 'short' })
const moneyFormat = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

/** Turn an API date (`YYYY-MM-DD`) into a local date, so it never shifts a day across time zones. */
export function parseDate(isoDate) {
  const [year, month, day] = isoDate.split('-').map(Number)
  return new Date(year, month - 1, day)
}

/** Turn a local date into an API date (`YYYY-MM-DD`). */
export function toIsoDate(date) {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

/** Find the date at the hotel at a moment, whatever the guest's own time zone. */
export function hotelToday(now = new Date()) {
  const parts = Object.fromEntries(
    hotelDateFormat.formatToParts(now).map(({ type, value }) => [type, value]),
  )
  return `${parts.year}-${parts.month}-${parts.day}`
}

/** Move an API date by a number of days. */
export function addDays(isoDate, days) {
  const date = parseDate(isoDate)
  date.setDate(date.getDate() + days)
  return toIsoDate(date)
}

/** Format an API date for display, for example "Jan 5, 2027". */
export function formatDate(isoDate) {
  return dateFormat.format(parseDate(isoDate))
}

/** Format an API timestamp as a local time of day, for example "3:45 PM". */
export function formatTime(isoTimestamp) {
  return timeFormat.format(new Date(isoTimestamp))
}

/** Count the nights between check-in and check-out. */
export function countNights(checkIn, checkOut) {
  const millisecondsPerDay = 24 * 60 * 60 * 1000
  return Math.round((parseDate(checkOut) - parseDate(checkIn)) / millisecondsPerDay)
}

/** Write a count with a singular or plural word, for example "1 night" or "3 nights". */
export function plural(count, word) {
  return count === 1 ? `1 ${word}` : `${count} ${word}s`
}

/** Describe a price difference for a guest, for example "You pay $60.00 more". */
export function differenceLabel(difference) {
  const amount = Number(difference)
  if (amount > 0) return `You pay ${formatMoney(amount)} more`
  if (amount < 0) return `You get ${formatMoney(-amount)} back`
  return 'No change in price'
}

/** Format an API money amount (a decimal string such as "240.00") as US dollars. */
export function formatMoney(amount) {
  return moneyFormat.format(Number(amount))
}
