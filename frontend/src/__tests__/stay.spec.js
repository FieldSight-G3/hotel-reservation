import { describe, expect, it } from 'vitest'

import {
  currentStep,
  draftQuery,
  earliestCheckOut,
  readDraft,
  stayErrors,
  unavailableReason,
} from '@/booking/stay'

const TODAY = '2027-01-10'
const stay = (overrides = {}) => ({
  checkIn: '2027-01-12',
  checkOut: '2027-01-15',
  guests: 2,
  roomTypeId: null,
  ...overrides,
})

describe('readDraft', () => {
  it('reads a complete query', () => {
    expect(
      readDraft({ check_in: '2027-01-12', check_out: '2027-01-15', guests: '2', room_type: '3' }),
    ).toEqual(stay({ roomTypeId: 3 }))
  })

  it('ignores malformed values', () => {
    expect(
      readDraft({ check_in: 'soon', check_out: ['2027-01-15'], guests: '99', room_type: '-1' }),
    ).toEqual({ checkIn: '', checkOut: '2027-01-15', guests: 1, roomTypeId: null })
  })
})

describe('readDraft with dates not on the calendar', () => {
  it.each(['2027-13-45', '2027-02-30'])('ignores %s', (date) => {
    expect(readDraft({ check_in: date, check_out: date })).toMatchObject({
      checkIn: '',
      checkOut: '',
    })
  })
})

describe('draftQuery', () => {
  it('round-trips through readDraft', () => {
    const draft = stay({ roomTypeId: 3 })
    expect(readDraft(draftQuery(draft, 'review'))).toEqual(draft)
    expect(draftQuery(draft, 'review').step).toBe('review')
  })

  it('leaves out what isn’t picked', () => {
    expect(draftQuery({ checkIn: '', checkOut: '', guests: 1, roomTypeId: null })).toEqual({
      guests: '1',
    })
  })
})

describe('stayErrors', () => {
  it('accepts a valid stay, including check-in today', () => {
    expect(stayErrors(stay(), TODAY)).toEqual({})
    expect(stayErrors(stay({ checkIn: TODAY }), TODAY)).toEqual({})
  })

  it.each([
    [{ checkIn: '' }, 'check_in', /Choose a check-in/],
    [{ checkIn: '2027-01-09' }, 'check_in', /today or later/],
    [{ checkOut: '' }, 'check_out', /Choose a check-out/],
    [{ checkOut: '2027-01-12' }, 'check_out', /after check-in/],
    [{ guests: 0 }, 'guests', /1 to 10/],
    [{ guests: 11 }, 'guests', /1 to 10/],
  ])('%j fails on %s', (change, field, message) => {
    expect(stayErrors(stay(change), TODAY)[field]).toMatch(message)
  })

  it('has no longest stay, matching the change rules', () => {
    expect(stayErrors(stay({ checkOut: '2027-06-01' }), TODAY)).toEqual({})
  })
})

describe('currentStep', () => {
  it('shows the step asked for when earlier choices are made', () => {
    expect(currentStep('room', stay(), TODAY)).toBe('room')
    expect(currentStep('review', stay({ roomTypeId: 3 }), TODAY)).toBe('review')
  })

  it('falls back to the rooms with something missing', () => {
    expect(currentStep('review', stay(), TODAY)).toBe('room')
    expect(currentStep('review', stay({ roomTypeId: 3, checkIn: '2027-01-01' }), TODAY)).toBe(
      'room',
    )
    expect(currentStep('stay', stay(), TODAY)).toBe('room')
    expect(currentStep(undefined, stay(), TODAY)).toBe('room')
  })
})

describe('earliestCheckOut', () => {
  it('is the day after check-in, or tomorrow', () => {
    expect(earliestCheckOut('2027-01-31', TODAY)).toBe('2027-02-01')
    expect(earliestCheckOut('', TODAY)).toBe('2027-01-11')
  })
})

describe('unavailableReason', () => {
  it('says when the room is too small', () => {
    expect(unavailableReason({ max_guests: 1 }, 2)).toBe('Sleeps at most 1 guest')
  })

  it('otherwise says the room is taken', () => {
    expect(unavailableReason({ max_guests: 2 }, 2)).toBe('Fully booked for these dates')
  })
})
