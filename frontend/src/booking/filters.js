/**
 * Filters for the room step: amenities, a top nightly price, free rooms only,
 * and the order to show room types in.
 *
 * Filters work on the room types `GET /api/availability/` already returned, so
 * changing one is instant and never hides the room type a guest has chosen.
 * Like the draft, they live in the URL query (`amenity`, `max_price`,
 * `available`, `sort`), so a refresh or a shared link keeps them.
 * @module booking/filters
 */

/** Orders the guest can pick from. The first is the default. */
export const SORTS = [
  { value: 'price', title: 'Price: low to high' },
  { value: '-price', title: 'Price: high to low' },
  { value: 'space', title: 'Most guests' },
  { value: 'name', title: 'Name' },
]

/**
 * @typedef {object} Filters
 * @property {string[]} amenities Room types must have every one of these.
 * @property {number | null} maxPrice Highest nightly price, or `null` for any.
 * @property {boolean} availableOnly Hide room types that can't be booked for the stay.
 * @property {string} sort One of {@link SORTS}.
 */

/** @type {Filters} */
export const NO_FILTERS = Object.freeze({
  amenities: [],
  maxPrice: null,
  availableOnly: false,
  sort: 'price',
})

function strings(value) {
  const list = Array.isArray(value) ? value : [value]
  return list.filter((item) => typeof item === 'string' && item !== '')
}

/**
 * Read filters from a route query, ignoring anything malformed.
 * @param {Record<string, unknown>} query The route's query.
 * @returns {Filters} The filters.
 */
export function readFilters(query) {
  const [price] = strings(query.max_price)
  const [sort] = strings(query.sort)
  return {
    amenities: [...new Set(strings(query.amenity))].sort(),
    maxPrice: /^\d+$/.test(price ?? '') ? Number(price) : null,
    availableOnly: strings(query.available)[0] === '1',
    sort: SORTS.some((item) => item.value === sort) ? sort : NO_FILTERS.sort,
  }
}

/**
 * Write filters as a route query, leaving out the defaults.
 * @param {Filters} filters The filters.
 * @returns {Record<string, string | string[]>} The query.
 */
export function filterQuery(filters) {
  const query = {}
  if (filters.amenities.length) query.amenity = [...filters.amenities].sort()
  if (filters.maxPrice !== null) query.max_price = String(filters.maxPrice)
  if (filters.availableOnly) query.available = '1'
  if (filters.sort !== NO_FILTERS.sort) query.sort = filters.sort
  return query
}

/**
 * Whether any filter hides room types. The order doesn't count.
 * @param {Filters} filters The filters.
 * @returns {boolean} True when some room types may be hidden.
 */
export function isFiltering(filters) {
  return filters.amenities.length > 0 || filters.maxPrice !== null || filters.availableOnly
}

/**
 * Every amenity the room types offer, A to Z.
 * @param {object[]} options Room types from the availability API.
 * @returns {string[]} The amenity names.
 */
export function amenityChoices(options) {
  return [...new Set(options.flatMap((option) => option.amenities ?? []))].sort()
}

/**
 * The nightly price range for the price filter, widened to whole tens.
 * @param {object[]} options Room types from the availability API.
 * @returns {{min: number, max: number}} The range; both 0 when there are none.
 */
export function priceRange(options) {
  if (!options.length) return { min: 0, max: 0 }
  const prices = options.map((option) => Number(option.nightly_price))
  return {
    min: Math.floor(Math.min(...prices) / 10) * 10,
    max: Math.ceil(Math.max(...prices) / 10) * 10,
  }
}

const byName = (a, b) => a.room_type_name.localeCompare(b.room_type_name)
const byPrice = (a, b) => Number(a.nightly_price) - Number(b.nightly_price)

const ORDER = {
  price: (a, b) => byPrice(a, b) || byName(a, b),
  '-price': (a, b) => byPrice(b, a) || byName(a, b),
  space: (a, b) => b.max_guests - a.max_guests || byPrice(a, b) || byName(a, b),
  name: byName,
}

/**
 * The room types that pass the filters, in the chosen order.
 * @param {object[]} options Room types from the availability API.
 * @param {Filters} filters The filters.
 * @returns {object[]} A new list; the input is left alone.
 */
export function applyFilters(options, filters) {
  return options
    .filter(
      (option) =>
        (!filters.availableOnly || option.available) &&
        (filters.maxPrice === null || Number(option.nightly_price) <= filters.maxPrice) &&
        filters.amenities.every((name) => option.amenities?.includes(name)),
    )
    .sort(ORDER[filters.sort] ?? ORDER.price)
}
