import { describe, expect, it } from 'vitest'

import { ApiError } from '@/api/client'
import { safeNext, toFormErrors } from '@/utils/errors'

describe('toFormErrors', () => {
  it('reads allauth field errors', () => {
    const error = new ApiError(400, {
      status: 400,
      errors: [
        { code: 'email_taken', param: 'email', message: 'A user is already registered.' },
        { code: 'invalid', message: 'Something general.' },
      ],
    })
    expect(toFormErrors(error)).toEqual({
      fields: { email: ['A user is already registered.'] },
      general: ['Something general.'],
      codes: ['email_taken', 'invalid'],
    })
  })

  it('reads DRF field, nested and detail errors', () => {
    const error = new ApiError(400, {
      phone: ['Enter a valid phone number.'],
      preferences: { bed_type: ['"waterbed" is not a valid choice.'] },
      non_field_errors: ['Nope.'],
    })
    expect(toFormErrors(error)).toEqual({
      fields: {
        phone: ['Enter a valid phone number.'],
        'preferences.bed_type': ['"waterbed" is not a valid choice.'],
      },
      general: ['Nope.'],
      codes: [],
    })
  })

  it('reads the API error shape with its code', () => {
    const error = new ApiError(409, {
      error: { code: 'room_unavailable', message: 'That room was just booked.' },
    })
    expect(toFormErrors(error)).toEqual({
      fields: {},
      general: ['That room was just booked.'],
      codes: ['room_unavailable'],
    })
  })

  it('reads API field errors, including dotted nested names', () => {
    const error = new ApiError(400, {
      error: {
        code: 'validation_error',
        message: 'Please check the highlighted fields.',
        fields: {
          phone: ['Enter a valid phone number.'],
          'preferences.bed_type': ['"waterbed" is not a valid choice.'],
        },
      },
    })
    expect(toFormErrors(error)).toEqual({
      fields: {
        phone: ['Enter a valid phone number.'],
        'preferences.bed_type': ['"waterbed" is not a valid choice.'],
      },
      general: ['Please check the highlighted fields.'],
      codes: ['validation_error'],
    })
  })

  it('falls back to the status message when the API error has no message', () => {
    const result = toFormErrors(new ApiError(401, { error: { code: 'not_authenticated' } }))
    expect(result.codes).toEqual(['not_authenticated'])
    expect(result.general[0]).toMatch(/sign in again/)
  })

  it('uses a friendly message when there is no body', () => {
    expect(toFormErrors(new ApiError(500, null)).general).toEqual([
      'Something went wrong on our side. Please try again.',
    ])
    expect(toFormErrors(new ApiError(403, null)).general[0]).toMatch(/permission/)
  })

  it('handles network failures without leaking details', () => {
    const result = toFormErrors(new TypeError('Failed to fetch at line 42'))
    expect(result.general[0]).toMatch(/could not reach the server/)
    expect(result.general[0]).not.toMatch(/line 42/)
  })
})

describe('safeNext', () => {
  it.each([
    ['/profile', '/profile'],
    ['/rooms?guests=2', '/rooms?guests=2'],
    ['https://evil.example', '/'],
    ['//evil.example', '/'],
    ['/\\evil.example', '/'],
    [undefined, '/'],
    [['/a', '/b'], '/'],
  ])('%j -> %s', (input, expected) => {
    expect(safeNext(input)).toBe(expected)
  })
})
