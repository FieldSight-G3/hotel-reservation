import { describe, expect, it } from 'vitest'

import {
  NO_FILTERS,
  amenityChoices,
  applyFilters,
  filterQuery,
  isFiltering,
  priceRange,
  readFilters,
} from '@/booking/filters'

const option = (id, name, price, maxGuests, amenities, available = true) => ({
  room_type_id: id,
  room_type_name: name,
  nightly_price: price,
  max_guests: maxGuests,
  amenities,
  available,
})

const OPTIONS = [
  option(1, 'Garden Queen', '129.00', 2, ['Wi-Fi', 'Garden view']),
  option(2, 'Willow King', '169.00', 2, ['Wi-Fi', 'Balcony'], false),
  option(3, 'Family Suite', '259.00', 4, ['Wi-Fi', 'Balcony', 'Kitchenette']),
]

const ids = (list) => list.map((item) => item.room_type_id)

describe('readFilters and filterQuery', () => {
  it('reads nothing as no filters, and writes no filters as nothing', () => {
    expect(readFilters({})).toEqual(NO_FILTERS)
    expect(filterQuery(NO_FILTERS)).toEqual({})
  })

  it('round-trips every filter', () => {
    const filters = {
      amenities: ['Balcony', 'Wi-Fi'],
      maxPrice: 200,
      availableOnly: true,
      sort: '-price',
    }
    expect(filterQuery(filters)).toEqual({
      amenity: ['Balcony', 'Wi-Fi'],
      max_price: '200',
      available: '1',
      sort: '-price',
    })
    expect(readFilters(filterQuery(filters))).toEqual(filters)
  })

  it('takes one amenity as a string and drops duplicates', () => {
    expect(readFilters({ amenity: 'Wi-Fi' }).amenities).toEqual(['Wi-Fi'])
    expect(readFilters({ amenity: ['Wi-Fi', 'Balcony', 'Wi-Fi'] }).amenities).toEqual([
      'Balcony',
      'Wi-Fi',
    ])
  })

  it('ignores a malformed price, flag or sort', () => {
    expect(readFilters({ max_price: '-5', available: 'yes', sort: 'random' })).toEqual(NO_FILTERS)
    expect(readFilters({ max_price: '12.5' }).maxPrice).toBeNull()
  })
})

describe('isFiltering', () => {
  it('counts filters that hide room types, not the order', () => {
    expect(isFiltering(NO_FILTERS)).toBe(false)
    expect(isFiltering({ ...NO_FILTERS, sort: 'name' })).toBe(false)
    expect(isFiltering({ ...NO_FILTERS, availableOnly: true })).toBe(true)
    expect(isFiltering({ ...NO_FILTERS, maxPrice: 100 })).toBe(true)
    expect(isFiltering({ ...NO_FILTERS, amenities: ['Wi-Fi'] })).toBe(true)
  })
})

describe('amenityChoices and priceRange', () => {
  it('lists each amenity once, A to Z', () => {
    expect(amenityChoices(OPTIONS)).toEqual(['Balcony', 'Garden view', 'Kitchenette', 'Wi-Fi'])
  })

  it('widens the price range to whole tens', () => {
    expect(priceRange(OPTIONS)).toEqual({ min: 120, max: 260 })
    expect(priceRange([])).toEqual({ min: 0, max: 0 })
  })
})

describe('applyFilters', () => {
  it('keeps everything, cheapest first, with no filters', () => {
    expect(ids(applyFilters([...OPTIONS].reverse(), NO_FILTERS))).toEqual([1, 2, 3])
  })

  it('needs every chosen amenity', () => {
    expect(ids(applyFilters(OPTIONS, { ...NO_FILTERS, amenities: ['Balcony'] }))).toEqual([2, 3])
    expect(
      ids(applyFilters(OPTIONS, { ...NO_FILTERS, amenities: ['Balcony', 'Kitchenette'] })),
    ).toEqual([3])
  })

  it('caps the nightly price, inclusive', () => {
    expect(ids(applyFilters(OPTIONS, { ...NO_FILTERS, maxPrice: 169 }))).toEqual([1, 2])
  })

  it('hides room types that cannot be booked when asked', () => {
    expect(ids(applyFilters(OPTIONS, { ...NO_FILTERS, availableOnly: true }))).toEqual([1, 3])
  })

  it('sorts by price down, space, or name', () => {
    expect(ids(applyFilters(OPTIONS, { ...NO_FILTERS, sort: '-price' }))).toEqual([3, 2, 1])
    expect(ids(applyFilters(OPTIONS, { ...NO_FILTERS, sort: 'space' }))).toEqual([3, 1, 2])
    expect(ids(applyFilters(OPTIONS, { ...NO_FILTERS, sort: 'name' }))).toEqual([3, 1, 2])
  })

  it('leaves the input alone', () => {
    const before = ids(OPTIONS)
    applyFilters(OPTIONS, { ...NO_FILTERS, sort: '-price' })
    expect(ids(OPTIONS)).toEqual(before)
  })
})
